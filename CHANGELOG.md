# Changelog

## [2.9.1](https://github.com/davidnoyes/givenergy-local/compare/v2.9.0...v2.9.1) (2027-01-02)


### Bug Fixes

* correct the battery power limits on the All-in-One ([#53](https://github.com/davidnoyes/givenergy-local/issues/53)) ([acd2ba6](https://github.com/davidnoyes/givenergy-local/commit/acd2ba6688453d36d8cac652666ccb698abf43ee))
* keep reading after a reply that can't be decoded ([#52](https://github.com/davidnoyes/givenergy-local/issues/52)) ([07966a3](https://github.com/davidnoyes/givenergy-local/commit/07966a3e46fb6ec0d53bdaff35f80ca3cec973c8))

## [2.9.0](https://github.com/davidnoyes/givenergy-local/compare/v2.8.5...v2.9.0) (2026-12-28)


### Features

* add lifetime battery charge and discharge sensors ([#50](https://github.com/davidnoyes/givenergy-local/issues/50)) ([7e1ae62](https://github.com/davidnoyes/givenergy-local/commit/7e1ae626287acafe8df9472437b77e87893520cd))

## [2.8.5](https://github.com/davidnoyes/givenergy-local/compare/v2.8.4...v2.8.5) (2026-12-26)


### Bug Fixes

* read charge slot 2 from the right registers on newer inverters ([#47](https://github.com/davidnoyes/givenergy-local/issues/47)) ([50ab117](https://github.com/davidnoyes/givenergy-local/commit/50ab117d0ffdd217a51874a602d0f5cfe2c5f5bb))
* show slots that reach midnight as active ([#48](https://github.com/davidnoyes/givenergy-local/issues/48)) ([3aeea3f](https://github.com/davidnoyes/givenergy-local/commit/3aeea3f096d6815f7ca6b210212919501b97d751))

## [2.8.4](https://github.com/davidnoyes/givenergy-local/compare/v2.8.3...v2.8.4) (2026-12-24)


### Bug Fixes

* recover cleanly when the connection is lost during a change ([#45](https://github.com/davidnoyes/givenergy-local/issues/45)) ([3001c67](https://github.com/davidnoyes/givenergy-local/commit/3001c67986bed2c4b61e348f9533d3790fb18f8e))
* show battery pause changes made outside Home Assistant ([#43](https://github.com/davidnoyes/givenergy-local/issues/43)) ([a158bd5](https://github.com/davidnoyes/givenergy-local/commit/a158bd558b3fca3fbab8b49827fee791d9098a45))

## [2.8.3](https://github.com/davidnoyes/givenergy-local/compare/v2.8.2...v2.8.3) (2026-12-21)


### Bug Fixes

* point the manifest at this fork and run HACS validation in full ([#41](https://github.com/davidnoyes/givenergy-local/issues/41)) ([4ad4972](https://github.com/davidnoyes/givenergy-local/commit/4ad4972bc643ee5ac6ae0ce0f16e044d9ec88dfd))

## [2.8.2](https://github.com/davidnoyes/givenergy-local/compare/v2.8.1...v2.8.2) (2026-12-21)


### Bug Fixes

* cap habluetooth below 10 so the test plugin's fixtures load ([822c256](https://github.com/davidnoyes/givenergy-local/commit/822c25695ae92c6bfa92672db0606efede0669a8))

## [2.8.1](https://github.com/davidnoyes/givenergy-local/compare/v2.8.0...v2.8.1) (2026-12-07)


### Bug Fixes

* restore CI on Python 3.14 and HA 2026.12 ([cd6773b](https://github.com/davidnoyes/givenergy-local/commit/cd6773be436a8a15c0781e1dd711cd2de3a97437))

## [2.8.0](https://github.com/davidnoyes/givenergy-local/compare/v2.7.1...v2.8.0) (2026-11-30)


### Features

* charge and discharge slot 1 start/end time entities ([d337513](https://github.com/davidnoyes/givenergy-local/commit/d337513b171aae7240bd401f7e7cf67ea194fdbc))
* charge and discharge slot 1 start/end time entities ([9da4dd0](https://github.com/davidnoyes/givenergy-local/commit/9da4dd04835c92716f1738285faa65a7a0c8a440))

## [2.7.1](https://github.com/davidnoyes/givenergy-local/compare/v2.7.0...v2.7.1) (2026-11-27)


### Bug Fixes

* treat out-of-range time slot registers as unset instead of failing the refresh ([edf26be](https://github.com/davidnoyes/givenergy-local/commit/edf26be16383de65d0ec06467ac73d06fa8b0f4b))
* treat out-of-range time slot registers as unset instead of failing the refresh ([d632ae2](https://github.com/davidnoyes/givenergy-local/commit/d632ae277bfd28a0e931b2a3a985d89545cf528a))

## [2.7.0](https://github.com/davidnoyes/givenergy-local/compare/v2.6.4...v2.7.0) (2026-11-27)


### Features

* add local brand assets from upstream ([#166](https://github.com/davidnoyes/givenergy-local/issues/166)) ([e3d45a2](https://github.com/davidnoyes/givenergy-local/commit/e3d45a28b2d723f167eee225f1db997915f291e0))

## [2.6.4](https://github.com/davidnoyes/givenergy-local/compare/v2.6.3...v2.6.4) (2026-11-27)


### Bug Fixes

* allow writes to battery pause registers (HR318-320) ([d66ce81](https://github.com/davidnoyes/givenergy-local/commit/d66ce81ddd5b290f0c27dd5de2ace635a9e27eb5))
* allow writes to battery pause registers (HR318-320) ([ad2d8af](https://github.com/davidnoyes/givenergy-local/commit/ad2d8affbc9dbeb2efad9fa9054d3bf173f3591e))

## [2.6.3](https://github.com/davidnoyes/givenergy-local/compare/v2.6.2...v2.6.3) (2026-10-09)


### Bug Fixes

* keep mypy passing with HA 2026.10 probatio schema types ([09ca33d](https://github.com/davidnoyes/givenergy-local/commit/09ca33dd7ecc1dd267d28fc5b17f5bf12320294c))
* keep mypy passing with HA 2026.10 probatio schema types ([b7b8116](https://github.com/davidnoyes/givenergy-local/commit/b7b8116e9b7c132a86008269aed9d1b87817f4c0))

## [2.6.2](https://github.com/davidnoyes/givenergy-local/compare/v2.6.1...v2.6.2) (2026-10-02)


### Bug Fixes

* measure clock drift from when the clock registers arrived ([49f190e](https://github.com/davidnoyes/givenergy-local/commit/49f190e72d2f274e4f7daaa072571e708e1bb1b0))
* measure clock drift from when the clock registers arrived ([4d5fe91](https://github.com/davidnoyes/givenergy-local/commit/4d5fe91e106784b75c250b997639c6cf9f1e7c8d))

## [2.6.1](https://github.com/davidnoyes/givenergy-local/compare/v2.6.0...v2.6.1) (2026-09-26)


### Bug Fixes

* bound inverter connect/close, back off reconnects, time-limit commands ([d0d5520](https://github.com/davidnoyes/givenergy-local/commit/d0d55202dc07053d042401e4a57ecd53382acd3f))
* drop duplicate register writes from a command batch ([dd2c0a6](https://github.com/davidnoyes/givenergy-local/commit/dd2c0a6ceeb56676f759c5b7c3f4749c80eabe33))
* port upstream fixes [#148](https://github.com/davidnoyes/givenergy-local/issues/148), [#151](https://github.com/davidnoyes/givenergy-local/issues/151), [#152](https://github.com/davidnoyes/givenergy-local/issues/152) into the fork ([e7d15c7](https://github.com/davidnoyes/givenergy-local/commit/e7d15c77363cb0185753a57c1316a82c5d2c5c92))
* skip PV and consumption updates when a component register is missing ([6eb36ef](https://github.com/davidnoyes/givenergy-local/commit/6eb36efc4f93817e2ec2387460dc59303ed3259a))

## [2.6.0](https://github.com/davidnoyes/givenergy-local/compare/v2.5.1...v2.6.0) (2026-09-26)


### Features

* expose the inverter clock and its drift as diagnostic sensors ([3a7a0a9](https://github.com/davidnoyes/givenergy-local/commit/3a7a0a93e2f61c404bcacdb0cf67e0a92b4b399a))
* expose the inverter clock and its drift as diagnostic sensors ([e966035](https://github.com/davidnoyes/givenergy-local/commit/e966035a55f3d908602f3ec3671eda0ae83f749e))

## [2.5.1](https://github.com/davidnoyes/givenergy-local/compare/v2.5.0...v2.5.1) (2026-09-23)


### Bug Fixes

* energy capacity state class and via_device deprecation on HA 2026.8+ ([f0651ad](https://github.com/davidnoyes/givenergy-local/commit/f0651adcd4298074d7a8896ce5d0b21d22a96927))
* energy capacity state class and via_device deprecation on HA 2026.8+ ([7cf753f](https://github.com/davidnoyes/givenergy-local/commit/7cf753f40c2e1e2d1f543470d9a443e6851da97b))
* restore required Run tests status check ([e176060](https://github.com/davidnoyes/givenergy-local/commit/e1760609b7f611d5a488f0e84f8dbde52a156473))

## [2.2.5](https://github.com/davidnoyes/givenergy-local/compare/v2.2.4...v2.2.5) (2026-03-28)


### Features

* improve reliability, compatibility, and setup UX ([#6](https://github.com/davidnoyes/givenergy-local/pull/6))

## [2.2.4](https://github.com/davidnoyes/givenergy-local/compare/v2.2.3...v2.2.4) (2026-03-08)


### Bug Fixes

* restore required Run tests status check ([e176060](https://github.com/davidnoyes/givenergy-local/commit/e1760609b7f611d5a488f0e84f8dbde52a156473))
