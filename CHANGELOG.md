# Changelog

## [0.24.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.23.0...v0.24.0) (2027-01-01)


### Features

* pass on newly opened pull requests from the PR watch relay ([#275](https://github.com/yschimke/compose-agent-plugins/issues/275)) ([8244b8d](https://github.com/yschimke/compose-agent-plugins/commit/8244b8d26f67c6d63d5b02981e539744d4366697))
* pass on review requests from the PR watch relay ([#277](https://github.com/yschimke/compose-agent-plugins/issues/277)) ([ad10b91](https://github.com/yschimke/compose-agent-plugins/commit/ad10b91e1ef98309d5fba6bfdc4ceb1c50b4548e))


### Bug Fixes

* **compose-render:** use the current command names in the Antigravity rules ([#272](https://github.com/yschimke/compose-agent-plugins/issues/272)) ([ec8bee1](https://github.com/yschimke/compose-agent-plugins/commit/ec8bee14a9778f523538696293dfcac919af93b5))
* name the Worker in the relay setup page's commands ([#276](https://github.com/yschimke/compose-agent-plugins/issues/276)) ([97ca0f5](https://github.com/yschimke/compose-agent-plugins/commit/97ca0f55f923abccc3aedc0f1e8330b8990a1ad9))
* vendor yschimke/skills at cd63706a12a2 ([#269](https://github.com/yschimke/compose-agent-plugins/issues/269)) ([d2f901a](https://github.com/yschimke/compose-agent-plugins/commit/d2f901aec18648efee46e95fcca69e2a4640444d))

## [0.23.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.22.0...v0.23.0) (2026-12-20)


### Features

* **pr-watch:** add Antigravity PreInvocation hook and dynamic child repo discovery ([#266](https://github.com/yschimke/compose-agent-plugins/issues/266)) ([35d7090](https://github.com/yschimke/compose-agent-plugins/commit/35d7090c6f74739ebb00411b81d06c5587d9ea39))

## [0.22.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.21.0...v0.22.0) (2026-12-20)


### Bug Fixes

* **pr-watch:** support Antigravity Remote rules and camelCase continuationActive ([#264](https://github.com/yschimke/compose-agent-plugins/issues/264)) ([c9465bd](https://github.com/yschimke/compose-agent-plugins/commit/c9465bd98a16fc9e0fac2b9e9ee2c7c3421d868a))

## [0.21.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.20.0...v0.21.0) (2026-12-20)


### Features

* **pr-watch:** support multi-project workspaces and periodic sidecar sweep ([#262](https://github.com/yschimke/compose-agent-plugins/issues/262)) ([0149f51](https://github.com/yschimke/compose-agent-plugins/commit/0149f51769312da453d03dc5ac94f040c26b779c))


### Bug Fixes

* vendor yschimke/skills at 2d8f8d3618c9 ([#244](https://github.com/yschimke/compose-agent-plugins/issues/244)) ([cd298bb](https://github.com/yschimke/compose-agent-plugins/commit/cd298bbc537df9a9713f384af06a75cb13253fc5))

## [0.20.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.19.0...v0.20.0) (2026-12-20)


### Features

* cursor installer installs the android-simulator command ([#250](https://github.com/yschimke/compose-agent-plugins/issues/250)) ([b771016](https://github.com/yschimke/compose-agent-plugins/commit/b77101603c144df2e4de82b01b96784dda39d43a))
* install the android-simulator command with the Antigravity plugin ([#248](https://github.com/yschimke/compose-agent-plugins/issues/248)) ([b1dff89](https://github.com/yschimke/compose-agent-plugins/commit/b1dff8979c68aa4e8400c12063df3aef3c8a63ed))
* **pr-watch:** add Antigravity sidecar and Cloudflare Worker GitHub App relay ([#255](https://github.com/yschimke/compose-agent-plugins/issues/255)) ([a0479e4](https://github.com/yschimke/compose-agent-plugins/commit/a0479e4694eec41484f5d7ea4439039fb821a152))
* **pr-watch:** skip draft PRs and honor post-activity cooldown in sidecar ([#260](https://github.com/yschimke/compose-agent-plugins/issues/260)) ([0058285](https://github.com/yschimke/compose-agent-plugins/commit/005828557e0aec353976685d6cc01f5355bcc959))


### Bug Fixes

* **pr-watch:** notify only the newest Antigravity session per PR or branch ([#259](https://github.com/yschimke/compose-agent-plugins/issues/259)) ([2fac873](https://github.com/yschimke/compose-agent-plugins/commit/2fac8730f673df2b24a546d790eafe3d3ef699b9))

## [0.19.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.18.0...v0.19.0) (2026-12-04)


### Features

* per-tool plugins for the Antigravity and OpenCode installers ([#238](https://github.com/yschimke/compose-agent-plugins/issues/238)) ([e30016c](https://github.com/yschimke/compose-agent-plugins/commit/e30016cd94f67eddc2a0a3357f2f26db964f508a))


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.29.0 ([#233](https://github.com/yschimke/compose-agent-plugins/issues/233)) ([0921c99](https://github.com/yschimke/compose-agent-plugins/commit/0921c99cc011f123849cf991d386a575d92ed227))
* keep OpenCode's render server working on a CLI older than 2.105.0 ([#239](https://github.com/yschimke/compose-agent-plugins/issues/239)) ([ccd5963](https://github.com/yschimke/compose-agent-plugins/commit/ccd59631a8e863e15d0832287a2b9a473c589cfa))
* vendor yschimke/skills at 640b3c14d9f6 ([#234](https://github.com/yschimke/compose-agent-plugins/issues/234)) ([996c818](https://github.com/yschimke/compose-agent-plugins/commit/996c818b252c651486188a20a2179dc0d4bef4aa))
* vendor yschimke/skills at 7544d6daf219 ([#241](https://github.com/yschimke/compose-agent-plugins/issues/241)) ([4b42121](https://github.com/yschimke/compose-agent-plugins/commit/4b42121b8036662f35e6c3ad7542fb5a13c43ccf))

## [0.18.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.17.0...v0.18.0) (2026-12-01)


### Features

* add optional pr-watch plugin for PR activity at stop points ([#213](https://github.com/yschimke/compose-agent-plugins/issues/213)) ([1103199](https://github.com/yschimke/compose-agent-plugins/commit/11031993f8fda1c43a7d3eaef10810959df190e2))
* **cursor:** install the targeted plugins with --plugin ([#226](https://github.com/yschimke/compose-agent-plugins/issues/226)) ([efa29e1](https://github.com/yschimke/compose-agent-plugins/commit/efa29e13128579b1bfe415b234744e75aa1150f6))
* **plugins:** add the targeted compose-render, android-simulator and compose-ui-builder plugins ([#223](https://github.com/yschimke/compose-agent-plugins/issues/223)) ([d6b7405](https://github.com/yschimke/compose-agent-plugins/commit/d6b74059bf3c135975423ad1b601c05efdaa5685))
* **plugins:** ship compose-catalog, compose-design-review and android-simulator, split from compose-preview ([#222](https://github.com/yschimke/compose-agent-plugins/issues/222)) ([cb1c157](https://github.com/yschimke/compose-agent-plugins/commit/cb1c157fc1c8e0710371a946ad681fae15e91d3b))
* **pr-watch:** tell the agent when a watched pull request is merged or closed ([#216](https://github.com/yschimke/compose-agent-plugins/issues/216)) ([8daadbd](https://github.com/yschimke/compose-agent-plugins/commit/8daadbd12c4f00d99afc072f5bb6692a83d6df40))
* **pr-watch:** wake idle Claude Code sessions with an asyncRewake background watcher ([#215](https://github.com/yschimke/compose-agent-plugins/issues/215)) ([5e41623](https://github.com/yschimke/compose-agent-plugins/commit/5e416230ba4fab357dcfe08bb780dc5ccc7eac5f))


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.27.0 ([#211](https://github.com/yschimke/compose-agent-plugins/issues/211)) ([f8139de](https://github.com/yschimke/compose-agent-plugins/commit/f8139de4434aa33795e307b18ed41b6df3581f0b))
* bundle the viewer from compose-preview-mcp v4.28.0 ([#232](https://github.com/yschimke/compose-agent-plugins/issues/232)) ([b03929e](https://github.com/yschimke/compose-agent-plugins/commit/b03929e38f8be809d36b11d79e368cf992da9364))
* **plugins:** keep compose-preview's Antigravity rules out of compose-render ([#224](https://github.com/yschimke/compose-agent-plugins/issues/224)) ([eeb3aab](https://github.com/yschimke/compose-agent-plugins/commit/eeb3aabcef05cf44f591ec8afe7c2f5531ed6b59))
* **pr-watch:** de-duplicate GraphQL results before re-reading truncated pull requests ([#218](https://github.com/yschimke/compose-agent-plugins/issues/218)) ([7644983](https://github.com/yschimke/compose-agent-plugins/commit/7644983995ae540cd868119a3a3542592517ffc1))
* **skills:** vendor android-simulator YAML fix and enforce SKILL.md YAML validation ([#227](https://github.com/yschimke/compose-agent-plugins/issues/227)) ([63fb074](https://github.com/yschimke/compose-agent-plugins/commit/63fb074f57c30744e9badcc99de0a169af13b92b))
* vendor yschimke/skills at f32621faf3ab ([#231](https://github.com/yschimke/compose-agent-plugins/issues/231)) ([8a7b6e5](https://github.com/yschimke/compose-agent-plugins/commit/8a7b6e5af4c48ddc0f5218bc76ca950461bb934d))
* vendor yschimke/skills at f7f43f93e0c2 ([#212](https://github.com/yschimke/compose-agent-plugins/issues/212)) ([26ed6b9](https://github.com/yschimke/compose-agent-plugins/commit/26ed6b9ae36a5e556def8258a40ace668c1df3b7))

## [0.17.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.16.0...v0.17.0) (2026-11-25)


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.26.0 ([#202](https://github.com/yschimke/compose-agent-plugins/issues/202)) ([8389ba5](https://github.com/yschimke/compose-agent-plugins/commit/8389ba51bba9132f84953327ae2327abde052dd8))
* vendor yschimke/skills at 58ae34abc9b9 ([#199](https://github.com/yschimke/compose-agent-plugins/issues/199)) ([dc66f9d](https://github.com/yschimke/compose-agent-plugins/commit/dc66f9d748311c018b83f1b225060d2275e4149f))


### Performance Improvements

* **compose-preview:** lazy-start MCP proxy and idle-shutdown sidecar ([#209](https://github.com/yschimke/compose-agent-plugins/issues/209)) ([e82270e](https://github.com/yschimke/compose-agent-plugins/commit/e82270e80f680499965de1924a487c8ffe1dc266))

## [0.16.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.15.0...v0.16.0) (2026-11-24)


### Features

* **compose-preview:** register simulator_open eager tool for Antigravity ([#206](https://github.com/yschimke/compose-agent-plugins/issues/206)) ([3c87b2a](https://github.com/yschimke/compose-agent-plugins/commit/3c87b2a34add064b624068407b1196e152abf2e7))


### Bug Fixes

* **sidecar:** prioritize simulator view over browse setup errors ([#200](https://github.com/yschimke/compose-agent-plugins/issues/200)) ([58bdde6](https://github.com/yschimke/compose-agent-plugins/commit/58bdde6da58dd2401fd19eb75bab767cf25c4c8f))

## [0.15.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.14.0...v0.15.0) (2026-11-20)


### Features

* **antigravity:** add logo, eager render tools, hook timeouts, and continuation_active guard ([#196](https://github.com/yschimke/compose-agent-plugins/issues/196)) ([3a1a731](https://github.com/yschimke/compose-agent-plugins/commit/3a1a731336701ac98c7cafe092b9e22fc8143b0d))
* **spike:** add --auto-probe mode for agent-driven MCP App checks ([#195](https://github.com/yschimke/compose-agent-plugins/issues/195)) ([1b90017](https://github.com/yschimke/compose-agent-plugins/commit/1b900170940ebf725461d1a9b9bb31e0b0b12239))
* **spike:** probe Antigravity v2.31 MCP Apps and file-viewer writes ([#193](https://github.com/yschimke/compose-agent-plugins/issues/193)) ([7367aef](https://github.com/yschimke/compose-agent-plugins/commit/7367aefedd201042247f70342d21145bb1e7c590))


### Bug Fixes

* **antigravity:** shorten MCP server keys and connect simulator sidebar ([#197](https://github.com/yschimke/compose-agent-plugins/issues/197)) ([541f5b4](https://github.com/yschimke/compose-agent-plugins/commit/541f5b4e01f4e63037fd7d89a596f4700b06d501))
* bundle the viewer from compose-preview-mcp v4.23.0 ([#191](https://github.com/yschimke/compose-agent-plugins/issues/191)) ([4784f4d](https://github.com/yschimke/compose-agent-plugins/commit/4784f4dbf718c03eef0073cc4eae4877aad2a0d4))

## [0.14.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.13.0...v0.14.0) (2026-11-07)


### Bug Fixes

* vendor yschimke/skills at ecdcc9b225e4 ([#182](https://github.com/yschimke/compose-agent-plugins/issues/182)) ([82a7797](https://github.com/yschimke/compose-agent-plugins/commit/82a77971dde832b5a8a63b6aea502af71adc16be))

## [0.13.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.12.0...v0.13.0) (2026-11-03)


### Features

* **cursor:** marketplace logo and preview/audit smoke ([#185](https://github.com/yschimke/compose-agent-plugins/issues/185)) ([9de9963](https://github.com/yschimke/compose-agent-plugins/commit/9de9963a3d05bbb098222f7c298cbf2cca8de642))

## [0.12.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.11.0...v0.12.0) (2026-11-02)


### ⚠ BREAKING CHANGES

* one compose-preview plugin for coding agents, with vendored skills ([#180](https://github.com/yschimke/compose-agent-plugins/issues/180))

### Features

* add a one-step Cursor plugin install ([#183](https://github.com/yschimke/compose-agent-plugins/issues/183)) ([22b20fb](https://github.com/yschimke/compose-agent-plugins/commit/22b20fb522146f4eff4736c6d3a32bec5edf88c3))
* one compose-preview plugin for coding agents, with vendored skills ([#180](https://github.com/yschimke/compose-agent-plugins/issues/180)) ([e9f1aee](https://github.com/yschimke/compose-agent-plugins/commit/e9f1aee4a28092e8409b143471d5674c92c1aeba))


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.17.0 ([#177](https://github.com/yschimke/compose-agent-plugins/issues/177)) ([8e966d4](https://github.com/yschimke/compose-agent-plugins/commit/8e966d46b472ff7224753708b1c15088c7b9a2d4))

## [0.11.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.10.0...v0.11.0) (2026-10-31)


### Features

* **compose-preview-pane:** show what each reload did, and how to load the pane ([#176](https://github.com/yschimke/compose-agent-plugins/issues/176)) ([f313250](https://github.com/yschimke/compose-agent-plugins/commit/f313250278fd6b767abe28f1ea1f32990a032f29))

## [0.10.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.9.0...v0.10.0) (2026-10-31)


### Features

* **compose-preview-pane:** reload the running app with the edited files, skipping Gradle ([#173](https://github.com/yschimke/compose-agent-plugins/issues/173)) ([e3f05b4](https://github.com/yschimke/compose-agent-plugins/commit/e3f05b43899ef4fded797d847cef0bc779ef8991))

## [0.9.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.8.0...v0.9.0) (2026-10-31)


### Features

* **mods:** warm the preview daemon on read and compile on edit, so renders answer in ~0.4 s ([#171](https://github.com/yschimke/compose-agent-plugins/issues/171)) ([d73d599](https://github.com/yschimke/compose-agent-plugins/commit/d73d599161ed61268d3c8adaebaa4ef6db807525))


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.13.0 ([#169](https://github.com/yschimke/compose-agent-plugins/issues/169)) ([134de97](https://github.com/yschimke/compose-agent-plugins/commit/134de97e75ba9bf33b8d6b81be0a6ae8f9aa1de3))
* **mods:** run the pane's simulator tab as compose-preview-mcp 4.13.0 answers it ([#168](https://github.com/yschimke/compose-agent-plugins/issues/168)) ([1665d2f](https://github.com/yschimke/compose-agent-plugins/commit/1665d2f93bb883d5a57e2422f4261b48f6202cff))

## [0.8.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.7.0...v0.8.0) (2026-10-31)


### Features

* **antigravity:** add Compose Preview sidecar, SessionStart hook, and launch simulator support ([#164](https://github.com/yschimke/compose-agent-plugins/issues/164)) ([fa6e46e](https://github.com/yschimke/compose-agent-plugins/commit/fa6e46eb7a51379561b74f7ff59c8b4289c315e8))
* **mods:** prototype a compose-preview pane mod ([#163](https://github.com/yschimke/compose-agent-plugins/issues/163)) ([d6e8365](https://github.com/yschimke/compose-agent-plugins/commit/d6e83654fb396033255a14bd8ad1679057f81f2b))
* **viewer:** bundle the compose-preview-server v3.131.0 viewer, and add a one-command viewer update ([#151](https://github.com/yschimke/compose-agent-plugins/issues/151)) ([f584c8d](https://github.com/yschimke/compose-agent-plugins/commit/f584c8d479fc9a03ca8bc544d162e6f1980fe91c))
* **viewer:** take the bundled viewer from compose-preview-mcp releases ([#154](https://github.com/yschimke/compose-agent-plugins/issues/154)) ([d329edb](https://github.com/yschimke/compose-agent-plugins/commit/d329edbabb50397e6e46ee00002752aae43f25f4))


### Bug Fixes

* bundle the viewer from compose-preview-mcp v4.0.0 ([#155](https://github.com/yschimke/compose-agent-plugins/issues/155)) ([80c6745](https://github.com/yschimke/compose-agent-plugins/commit/80c674562c7d5a8961e651e046780d8527f24613))
* bundle the viewer from compose-preview-mcp v4.12.0 ([#162](https://github.com/yschimke/compose-agent-plugins/issues/162)) ([c2dd317](https://github.com/yschimke/compose-agent-plugins/commit/c2dd317ed87880f99227632fe7f12ede318e2c3c))
* **mods:** match the compose-preview CLI and MCP server as ComposeStarter answers them ([#166](https://github.com/yschimke/compose-agent-plugins/issues/166)) ([ff17bea](https://github.com/yschimke/compose-agent-plugins/commit/ff17bea451fd1216b324742f54a1b8843a12f41f))
* **sidecar:** resolve open workspace from Antigravity hooks, env, and MCP registry ([#167](https://github.com/yschimke/compose-agent-plugins/issues/167)) ([75f3abf](https://github.com/yschimke/compose-agent-plugins/commit/75f3abff58af98b650294863f85e60bddf2ab83f))

## [0.7.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.6.0...v0.7.0) (2026-10-12)


### Features

* **hooks:** put an installed compose-preview CLI on Claude Code's PATH and clear legacy installer env entries ([#145](https://github.com/yschimke/compose-agent-plugins/issues/145)) ([dfcdeee](https://github.com/yschimke/compose-agent-plugins/commit/dfcdeee810574b57f805387e88f012b4ad4fd3a1))


### Bug Fixes

* **design-reviewer:** load in Antigravity, keep local reviews local, and support the CLI path without MCP ([#148](https://github.com/yschimke/compose-agent-plugins/issues/148)) ([2b85706](https://github.com/yschimke/compose-agent-plugins/commit/2b857062f277c754bcf74b92dbb5d30bd775bfd5))

## [0.6.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.5.0...v0.6.0) (2026-10-11)


### Features

* **codex:** streamline local design-to-code workflows ([#136](https://github.com/yschimke/compose-agent-plugins/issues/136)) ([f64506e](https://github.com/yschimke/compose-agent-plugins/commit/f64506e2275938cf6cc0e3df1a3de2d808600769))
* fix Claude reviewer tool names, add Antigravity rules and an OpenCode bundle ([#139](https://github.com/yschimke/compose-agent-plugins/issues/139)) ([fe12460](https://github.com/yschimke/compose-agent-plugins/commit/fe12460d85d6fd35d0dbd1f9af3302b96ba6fe49))


### Bug Fixes

* **codex:** replace expired Compose Preview app registration ([#142](https://github.com/yschimke/compose-agent-plugins/issues/142)) ([05c4453](https://github.com/yschimke/compose-agent-plugins/commit/05c445345fff28a5ee23a42faf98b3d0a8ad9c4f))
* **design-reviewer:** return findings for a recorded-home design when publishing is not authorized ([#138](https://github.com/yschimke/compose-agent-plugins/issues/138)) ([516d14c](https://github.com/yschimke/compose-agent-plugins/commit/516d14c85c32be0485087c5b6dfea8038cdcda37))
* regenerate the OpenCode design-reviewer agent ([#140](https://github.com/yschimke/compose-agent-plugins/issues/140)) ([090d166](https://github.com/yschimke/compose-agent-plugins/commit/090d166fcf63be3748c483deb1adb86818a8ba11))

## [0.5.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.4.0...v0.5.0) (2026-10-10)


### Features

* present audit results consistently across agents ([#132](https://github.com/yschimke/compose-agent-plugins/issues/132)) ([a94e0fb](https://github.com/yschimke/compose-agent-plugins/commit/a94e0fb3b7d882141259ce5ab103fde5cecac67e))

## [0.4.0](https://github.com/yschimke/compose-agent-plugins/compare/v0.3.0...v0.4.0) (2026-10-10)


### Features

* route catalog guideline reviews across supported agents ([59e73de](https://github.com/yschimke/compose-agent-plugins/commit/59e73dead308a12334a852b3304d9d04294ce00e))
* route catalog guideline reviews across supported agents ([b67019c](https://github.com/yschimke/compose-agent-plugins/commit/b67019c771bcbc2ebc69d0b8ba1beb707d296edc))


### Bug Fixes

* bootstrap release notes and adopt shared merge policy ([7b6e854](https://github.com/yschimke/compose-agent-plugins/commit/7b6e854056573d5cac2011ef3ef10dd23142f596))
* bootstrap release notes and adopt shared merge policy ([79b565b](https://github.com/yschimke/compose-agent-plugins/commit/79b565b39b4120b8743561e3bd5fd5b84de23005))

## Baseline

Release notes are maintained by release-please after this baseline.
