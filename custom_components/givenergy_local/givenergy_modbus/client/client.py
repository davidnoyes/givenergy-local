import asyncio
import logging
import socket
from asyncio import Future, Queue, StreamReader, StreamWriter, Task
from datetime import UTC, datetime
from typing import Callable, Dict, List, Optional, Tuple

from custom_components.givenergy_local.givenergy_modbus.client.commands import (
    CommandBuilder,
)
from custom_components.givenergy_local.givenergy_modbus.exceptions import (
    CommunicationError,
    ExceptionBase,
    InvalidPduState,
)
from custom_components.givenergy_local.givenergy_modbus.framer import (
    ClientFramer,
    Framer,
)
from custom_components.givenergy_local.givenergy_modbus.model.inverter import (
    Model,
    has_ten_slots,
)
from custom_components.givenergy_local.givenergy_modbus.model.plant import Plant
from custom_components.givenergy_local.givenergy_modbus.pdu import (
    HeartbeatRequest,
    ReadHoldingRegistersResponse,
    TransparentRequest,
    TransparentResponse,
    WriteHoldingRegisterResponse,
)
from custom_components.givenergy_local.givenergy_modbus.pdu.read_registers import (
    ReadRegistersResponse,
)

_logger = logging.getLogger(__name__)

# Holding registers 35-40 hold the inverter clock (year, month, day, hour, minute, second).
_CLOCK_REGISTERS = range(35, 41)
# Slave addresses whose responses Plant.update treats as the inverter's own.
_INVERTER_SLAVE_ADDRESSES = (0x32, 0x11, 0x00)


def _carries_clock(message: TransparentResponse) -> bool:
    """Return True if the message is a successful read covering all the clock registers."""
    return (
        isinstance(message, ReadHoldingRegistersResponse)
        and not message.error
        and message.slave_address in _INVERTER_SLAVE_ADDRESSES
        and message.base_register <= _CLOCK_REGISTERS.start
        and message.base_register + message.register_count >= _CLOCK_REGISTERS.stop
    )


class Client:
    """Asynchronous client utilising long-lived connections to a network device."""

    framer: Framer
    expected_responses: "Dict[int, Future[TransparentResponse]]"
    plant: Plant
    command_builder: CommandBuilder
    # refresh_count: int = 0
    # debug_frames: Dict[str, Queue]
    connected: bool
    reader: StreamReader
    writer: StreamWriter
    network_consumer_task: Task
    network_producer_task: Task

    tx_queue: "Queue[Tuple[bytes, Optional[Future]]]"
    # When the clock registers last arrived. The dongle also relays the GivEnergy cloud's
    # and app's reads, so this can be later than our own last full refresh.
    clock_received_at: Optional[datetime]

    def __init__(self, host: str, port: int, connect_timeout: float = 2.0) -> None:
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self.framer = ClientFramer()
        self.expected_responses = {}
        self.connected = False
        self.clock_received_at = None
        self.plant = Plant()
        self.command_builder = CommandBuilder()
        self.tx_queue = Queue(maxsize=20)
        # self.debug_frames = {
        #     'all': Queue(maxsize=1000),
        #     'error': Queue(maxsize=1000),
        # }

    async def connect(self) -> None:
        """Connect to the remote host and start background tasks."""
        try:
            connection = asyncio.open_connection(
                host=self.host, port=self.port, flags=socket.TCP_NODELAY
            )
            self.reader, self.writer = await asyncio.wait_for(
                connection, timeout=self.connect_timeout
            )
        except OSError as e:
            raise CommunicationError(
                f"Error connecting to {self.host}:{self.port}"
            ) from e
        # Never carry requests over from an earlier connection: nobody is waiting for them
        # any more, and a setting must not be written late.
        self.tx_queue = Queue(maxsize=20)
        self.framer = ClientFramer()  # which may hold part of a frame from then
        self.network_consumer_task = asyncio.create_task(
            self._task_network_consumer(), name="network_consumer"
        )
        self.network_producer_task = asyncio.create_task(
            self._task_network_producer(), name="network_producer"
        )
        # asyncio.create_task(self._task_dump_queues_to_files(), name='dump_queues_to_files'),
        self.connected = True
        _logger.info("Connection established to %s:%d", self.host, self.port)

    async def detect_plant(self, timeout: int = 1, retries: int = 3) -> None:
        """Detect inverter capabilities that influence how subsequent requests are made.

        A full refresh of all data is performed in the process."""

        # Refresh the core set of registers that work across all inverters
        _logger.info("Performing model detection")
        await self.refresh_plant(
            True,
            max_batteries=0,
            timeout=timeout,
            retries=retries,
            include_additional=False,
        )

        # Different models accept slightly different commands, for example, querying an
        # AIO for battery information will time out. Now we know the model, refresh
        # all data again.
        _logger.info(
            "Detecting additional capabilities based on model: %s",
            Model(self.plant.inverter.model).name,
        )
        self.command_builder = CommandBuilder(self.plant.inverter.model)
        await self.refresh_plant(
            True, timeout=timeout, retries=retries, include_additional=False
        )

        # Use that to detect the number of batteries
        self.plant.detect_batteries()
        _logger.info(
            "Detected %d external %s connected",
            self.plant.number_batteries,
            "battery" if self.plant.number_batteries == 1 else "batteries",
        )

        # Some devices support additional registers
        # When unsupported, devices appear to simply ignore requests
        # If we had a clear mapping of what's supported across models/generations,
        # this could be moved to the CommandBuilder
        _logger.info(
            "Checking whether your inverter supports additonal features - some requests may fail"
        )
        possible_additional_holding_registers = [300]
        inverter = self.plant.inverter
        if has_ten_slots(inverter.device_type_code, inverter.arm_firmware_version):
            possible_additional_holding_registers.append(240)
        for hr in possible_additional_holding_registers:
            try:
                reqs = self.command_builder.refresh_additional_holding_registers(hr)
                await self.execute(reqs, timeout=timeout, retries=retries)
                _logger.info(
                    "Detected additional holding register support (base_register=%d)",
                    hr,
                )
                # Already present if this is a reconnect with an existing plant
                if hr not in self.plant.additional_holding_registers:
                    self.plant.additional_holding_registers.append(hr)
            except asyncio.TimeoutError:
                _logger.debug(
                    "Inverter did not respond to holding register query (base_register=%d)",
                    hr,
                )
        _logger.info(
            "Finished checking whether your inverter supports additonal features"
        )

    async def close(self) -> None:
        """Disconnect from the remote host and clean up tasks and queues."""
        if not self.connected:
            return

        _logger.debug("Disconnecting and cleaning up")

        self.connected = False

        # Let go of everything that belongs to this connection before waiting for the socket
        # to close. That can take seconds, and a new connection may be open by then.
        writer = self.__dict__.pop("writer", None)
        reader = self.__dict__.pop("reader", None)
        tasks = [
            self.__dict__.pop(name, None)
            for name in ("network_producer_task", "network_consumer_task")
        ]
        self.expected_responses = {}

        # Fail waiting requests, not cancel them: to their callers a cancellation would look
        # as if they had been told to stop themselves.
        while not self.tx_queue.empty():
            _, future = self.tx_queue.get_nowait()
            if future and not future.done():
                future.set_exception(CommunicationError("Connection closed"))

        # Either task may be what is closing the connection. It ends by itself after this.
        for task in tasks:
            if task and task is not asyncio.current_task():
                task.cancel()

        if reader:
            reader.feed_eof()
            reader.set_exception(RuntimeError("cancelling"))

        if writer:
            writer.close()
            try:
                await writer.wait_closed()
            except asyncio.CancelledError:
                # Taking too long. Cut it off, so that the dongle gets its connection back.
                writer.transport.abort()
                raise
            except OSError as e:
                _logger.debug("The connection had already failed: %s", e)

        # self.debug_frames = {
        #     'all': Queue(maxsize=1000),
        #     'error': Queue(maxsize=1000),
        # }

    async def refresh_plant(
        self,
        full_refresh: bool = True,
        max_batteries: int = 5,
        timeout: float = 1.0,
        retries: int = 0,
        include_additional: bool = True,
    ) -> Plant:
        """Refresh data about the Plant."""
        reqs = self.command_builder.refresh_plant_data(
            full_refresh, self.plant.number_batteries, max_batteries
        )
        await self.execute(reqs, timeout=timeout, retries=retries)

        # Optional features, such as battery pause, can be changed outside this client.
        # Losing one of these replies must not fail or hold up a refresh that is otherwise
        # good, so ask only once and keep the last known values until the next full refresh.
        if full_refresh and include_additional:
            for hr in self.plant.additional_holding_registers:
                if not self.connected:
                    break
                try:
                    await self.execute(
                        self.command_builder.refresh_additional_holding_registers(hr),
                        timeout=timeout,
                        retries=0,
                    )
                except (asyncio.TimeoutError, CommunicationError):
                    _logger.debug(
                        "Keeping the last known values (base_register=%d)", hr
                    )
        return self.plant

    async def watch_plant(
        self,
        handler: Optional[Callable] = None,
        refresh_period: float = 15.0,
        max_batteries: int = 5,
        timeout: float = 1.0,
        retries: int = 0,
        passive: bool = False,
    ):
        """Refresh data about the Plant."""
        await self.connect()
        self.plant.detect_batteries()
        while True:
            if handler:
                handler()
            await asyncio.sleep(refresh_period)
            if not passive:
                reqs = self.command_builder.refresh_plant_data(
                    False, self.plant.number_batteries
                )
                await self.execute(
                    reqs, timeout=timeout, retries=retries, return_exceptions=True
                )

    async def one_shot_command(
        self, requests: list[TransparentRequest], timeout=1.5, retries=0
    ) -> None:
        """Run a single set of requests and return."""
        await self.connect()
        await self.execute(requests, timeout=timeout, retries=retries)

    async def _task_network_consumer(self):
        """Task for orchestrating incoming data."""
        while hasattr(self, "reader") and self.reader and not self.reader.at_eof():
            frame = await self.reader.read(300)
            # await self.debug_frames['all'].put(frame)
            async for message in self.framer.decode(frame):
                if isinstance(message, ExceptionBase):
                    self._log_error_response(message)
                    continue
                else:
                    _logger.debug("Processing %s", message)

                if isinstance(message, HeartbeatRequest):
                    _logger.debug("Responding to HeartbeatRequest")
                    await self.tx_queue.put(
                        (message.expected_response().encode(), None)
                    )
                    continue
                if not isinstance(message, TransparentResponse):
                    _logger.warning(
                        "Received unexpected message type for a client: %s", message
                    )
                    continue
                if isinstance(message, WriteHoldingRegisterResponse):
                    if message.error:
                        _logger.warning("%s", message)
                    else:
                        _logger.info("%s", message)

                future = self.expected_responses.get(message.shape_hash())

                if future and not future.done():
                    future.set_result(message)
                # try:
                self.plant.update(message)
                if _carries_clock(message):
                    self.clock_received_at = datetime.now(UTC)
                # except RegisterCacheUpdateFailed as e:
                #     # await self.debug_frames['error'].put(frame)
                #     _logger.debug(f'Ignoring {message}: {e}')
        _logger.debug(
            "network_consumer reader at EOF, cannot continue, closing connection"
        )
        await self.close()

    async def _task_network_producer(self, tx_message_wait: float = 0.25):
        """Producer loop to transmit queued frames with an appropriate delay."""
        while hasattr(self, "writer") and self.writer and not self.writer.is_closing():
            message, future = await self.tx_queue.get()
            if future and future.done():
                # The caller has given up, and may have reported a change as failed.
                self.tx_queue.task_done()
                continue
            self.writer.write(message)
            await self.writer.drain()
            self.tx_queue.task_done()
            if future and not future.done():
                future.set_result(True)
            await asyncio.sleep(tx_message_wait)
        _logger.debug(
            "network_producer writer is closing, cannot continue, closing connection"
        )
        await self.close()

    # async def _task_dump_queues_to_files(self):
    #     """Task to periodically dump debug message frames to disk for debugging."""
    #     while True:
    #         await asyncio.sleep(30)
    #         if self.debug_frames:
    #             os.makedirs('debug', exist_ok=True)
    #             for name, queue in self.debug_frames.items():
    #                 if not queue.empty():
    #                     async with aiofiles.open(f'{os.path.join("debug", name)}_frames.txt', mode='a') as str_file:
    #                         await str_file.write(f'# {arrow.utcnow().timestamp()}\n')
    #                         while not queue.empty():
    #                             item = await queue.get()
    #                             await str_file.write(item.hex() + '\n')

    async def execute(
        self,
        requests: list[TransparentRequest],
        timeout: float,
        retries: int,
        return_exceptions: bool = False,
    ) -> "List[TransparentResponse | BaseException]":
        """Helper to perform multiple requests in bulk.

        If one fails, the others are given up as well, so that none is sent afterwards."""
        tasks = [
            asyncio.ensure_future(
                self.send_request_and_await_response(
                    m, timeout=timeout, retries=retries
                )
            )
            for m in requests
        ]
        try:
            return await asyncio.gather(*tasks, return_exceptions=return_exceptions)
        finally:
            for task in tasks:
                task.cancel()

    async def send_request_and_await_response(
        self, request: TransparentRequest, timeout: float, retries: int
    ) -> TransparentResponse:
        """Send a request to the remote, await and return the response."""
        raw_frame = request.encode()

        # mark the expected response
        expected_response = request.expected_response()
        expected_shape_hash = expected_response.shape_hash()

        tries = 0
        while tries <= retries:
            tries += 1
            existing_response_future = self.expected_responses.get(expected_shape_hash)
            if existing_response_future and not existing_response_future.done():
                _logger.debug(
                    "Cancelling existing in-flight request and replacing: %s", request
                )
                existing_response_future.set_exception(
                    CommunicationError("Replaced by a newer request")
                )
                # Whoever sent it may be gone, and asyncio reports errors nobody looks at.
                existing_response_future.exception()
            response_future: Future[TransparentResponse] = (
                asyncio.get_event_loop().create_future()
            )
            self.expected_responses[expected_shape_hash] = response_future

            frame_sent = asyncio.get_event_loop().create_future()
            await self.tx_queue.put((raw_frame, frame_sent))
            await asyncio.wait_for(
                frame_sent, timeout=self.tx_queue.qsize() + 1
            )  # this should only happen if the producer task is stuck

            _logger.debug("Request sent (attempt %d): %s", tries, request)

            try:
                await asyncio.wait_for(response_future, timeout=timeout)
                if response_future.done():
                    response = response_future.result()
                    if tries > 1:
                        _logger.debug("Received %s after %d attempts", response, tries)
                    if response.error:
                        _logger.error("Received error response, retrying: %s", response)
                    else:
                        return response
            except asyncio.TimeoutError:
                pass

            if tries <= retries:
                _logger.debug(
                    "Timeout awaiting %s, attempting retry %d of %d",
                    expected_response,
                    tries,
                    retries,
                )

        _logger.warning(
            "Timeout awaiting %s after %d tries at %ds, giving up",
            expected_response,
            tries,
            timeout,
        )
        raise asyncio.TimeoutError()

    def _log_error_response(self, exception: ExceptionBase):
        """Log error responses in a helpful way to aid debugging."""
        if isinstance(exception, InvalidPduState):
            if isinstance(pdu := exception.pdu, ReadRegistersResponse):
                # We say 'possibly', because a corrupt PDU may contain garbage values
                _logger.warning(
                    "Decoding response (possibly %s) resulted in exception: %s",
                    pdu,
                    exception,
                )
                return

        _logger.warning(
            "Response processing resulted in exception: %s",
            exception,
        )
