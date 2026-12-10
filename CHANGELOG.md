# Changelog

## v20.0.8 (2026-12-10)

### Refactor

- extract the plugin selection decisions from load_plugins (PRA-987)

## v20.0.7 (2026-12-10)

### Fix

- **deps**: update pragmatiks-sdk to v38.1.4 (#215)

## v20.0.6 (2026-12-10)

### Fix

- **deps**: update pragmatiks-sdk to v38.1.3 (#214)

## v20.0.5 (2026-12-10)

### Fix

- authenticate shell completion with the root --token and drop its unreachable missing-context branch (PRA-987)
- **deps**: update pragmatiks-sdk to v38.1.2 (#212)

### Refactor

- extract the resource identifier completion filters and candidates into pure functions (PRA-987)

## v20.0.4 (2026-12-09)

### Fix

- **deps**: update pragmatiks-sdk to v38.1.1 (#211)

## v20.0.3 (2026-12-09)

### Fix

- drop the always-null author kind from provider output (PRA-987)

### Refactor

- name the failed resource finder after the id it returns and trim the @path inliner docstring (PRA-987)
- inject the watch clocks, extract the teardown poll decisions and rename the @path inliner (PRA-987)

## v20.0.2 (2026-12-09)

### Fix

- read an empty config file as the default config (PRA-987)
- write the credentials file readable only by its owner from the start (PRA-987)

### Refactor

- resolve config paths at call time and pass them to pure helpers (PRA-987)

## v20.0.1 (2026-12-09)

### Fix

- **deps**: update pragmatiks-sdk to v38.1.0 (#206)

## v20.0.0 (2026-12-07)

### Feat

- delete an organization and wait for it (PRA-521)
- show why an organization bootstrap failed (PRA-518)
- show the organization's stored status and slug (PRA-517)


- require pragmatiks-sdk 38 (PRA-521)

## v19.0.0 (2026-12-06)

### BREAKING CHANGE

- the --orphan-resources option of `pragma projects delete` is
removed, and a real delete requires the project name as confirmation.

### Feat

- delete a project with its resources (PRA-1073)

## v18.0.0 (2026-11-29)

### BREAKING CHANGE

- pragma providers uninstall drops --cascade.

### Feat

- uninstall a provider without --cascade and show what it waits on

## v17.17.0 (2026-11-29)

### Feat

- add delete --force and list --abandoned for failed teardowns (PRA-515)

## v17.16.4 (2026-11-29)

### Fix

- **deps**: update pragmatiks-sdk to v35.1.0 (#199)

## v17.16.3 (2026-11-29)

### Fix

- **deps**: update pragmatiks-sdk to v35.0.1 (#198)

## v17.16.2 (2026-11-29)

### Refactor

- name the completion client helper for its I/O (PRA-1061)
- drop habitual leading underscores (PRA-1061)

## v17.16.1 (2026-11-29)

### Fix

- **deps**: update pragmatiks-sdk to v35.0.0

## v17.16.0 (2026-11-26)

### Feat

- **resources**: follow the deactivate and delete cascades (PRA-502)

### Fix

- **deps**: update pragmatiks-sdk to v33.0.1 (#193)

## v17.15.0 (2026-11-21)

### Feat

- **resources**: label secret fields from format: password in describe

### Fix

- **deps**: require pragmatiks-sdk 33 for format: password schemas

## v17.14.1 (2026-11-21)

### Fix

- **resources**: offer the --since hint when a log follow ends at host drain (PRA-1011, PRA-1012)

## v17.14.0 (2026-11-21)

### Feat

- **resources**: plan file uploads from the resource's file reference (PRA-1020)

## v17.13.3 (2026-11-21)

### Fix

- **deps**: update pragmatiks-sdk to v32.2.0 (#189)

## v17.13.2 (2026-11-21)

### Fix

- **deps**: update pragmatiks-sdk to v32.1.0 (#187)

## v17.13.1 (2026-11-21)

### Fix

- **deps**: update pragmatiks-sdk to v32.0.1 (#186)

## v17.13.0 (2026-11-21)

### Feat

- **files**: stream file uploads straight to storage

## v17.12.0 (2026-11-20)

### Feat

- **resources**: show and follow a resource's logs (PRA-479)

## v17.11.3 (2026-11-20)

### Fix

- **deps**: update pragmatiks-sdk to v30.1.2 (#182)

## v17.11.2 (2026-11-20)

### Fix

- **deps**: update pragmatiks-sdk to v30.1.1 (#181)

## v17.11.1 (2026-11-20)

### Fix

- **auth**: accept an API key in whoami and token

## v17.11.0 (2026-11-18)

### Feat

- add api-keys commands and auth login --with-token (PRA-983)

## v17.10.2 (2026-11-18)

### Fix

- **deps**: update pragmatiks-sdk to v30.1.0 (#177)

## v17.10.1 (2026-11-17)

### Fix

- **deps**: update pragmatiks-sdk to v30.0.0

## v17.10.0 (2026-11-12)

### Feat

- **resources**: filter the resource list by health (PRA-860)

## v17.9.0 (2026-11-12)

### Feat

- add pragma resources vitals (PRA-855)

### Refactor

- name the vitals color and the printed vitals apart from the command (PRA-855)

## v17.8.1 (2026-11-12)

### Fix

- **resources**: upload apply files into the applied project (PRA-593)

## v17.8.0 (2026-11-12)

### Feat

- add pragma resources history (PRA-859)

## v17.7.3 (2026-11-12)

### Fix

- **deps**: update pragmatiks-sdk to v27.7.0 (#165)

## v17.7.2 (2026-11-12)

### Fix

- **deps**: update pragmatiks-sdk to v27.6.0 (#164)

## v17.7.1 (2026-11-08)

### Fix

- call the provider list the catalog and document every list option (PRA-955)

## v17.7.0 (2026-11-08)

### Feat

- show whether each resource schema is serving (PRA-908)

### Fix

- **deps**: update pragmatiks-sdk to v27.5.0 (#161)

## v17.6.1 (2026-11-08)

### Fix

- declare click as a direct dependency

## v17.6.0 (2026-11-08)

### Feat

- describe shows the resource that owns a resource (PRA-898)

## v17.5.1 (2026-11-08)

### Fix

- **deps**: update pragmatiks-sdk to v27.4.1 (#159)

## v17.5.0 (2026-11-08)

### Feat

- add organizations members leave and document organizations me and status

## v17.4.3 (2026-11-08)

### Fix

- **deps**: update pragmatiks-sdk to v27.4.0 (#158)

## v17.4.2 (2026-11-08)

### Fix

- stop installing pragma lint and semgrep with the CLI (PRA-933)

## v17.4.1 (2026-11-08)

### Refactor

- validate resource IDs without a dropped parse result (PRA-733)

## v17.4.0 (2026-11-08)

### Feat

- print each reached resource's state on teardown impact lines (PRA-861)

## v17.3.0 (2026-11-08)

### Feat

- **projects**: show the project commands use and where it comes from (PRA-342)

## v17.2.0 (2026-11-08)

### Feat

- **providers**: add pragma providers wait to resume an unsettled publish (PRA-715)

### Refactor

- rename get_auth_url to derive_auth_url (PRA-456)

## v17.1.0 (2026-11-07)

### Feat

- hint at use-context after logging in to an inactive context (PRA-468)

### Fix

- **errors**: read the one detail error envelope (PRA-700)
- **deps**: cap pragmatiks-sdk below the next unverified major (PRA-711)

### Refactor

- read the SDK client through its public accessors (PRA-469)

## v17.0.1 (2026-11-07)

### Fix

- **deps**: update pragmatiks-sdk to v27.3.0 (#145)

## v17.0.0 (2026-11-07)

### BREAKING CHANGE

- providers init no longer accepts --output/-o and -d now
means --directory; -c on providers install and -t on resources list,
tags add and tags remove are removed; preambles moved to stderr.

### Feat

- give CLI short flags one meaning and send preambles to stderr

## v16.4.2 (2026-11-07)

### Fix

- **deps**: require pragmatiks-lint[check]>=0.9.1 (PRA-932)

## v16.4.1 (2026-11-07)

### Fix

- **deps**: require pragmatiks-lint[check]>=0.9.0 and adopt the check-uv-pip hook

## v16.4.0 (2026-11-07)

### Feat

- add organization member and account deletion commands (PRA-851)

### Fix

- **deps**: update pragmatiks-sdk to v27.2.0

## v16.3.7 (2026-11-07)

### Fix

- **deps**: update pragmatiks-sdk to v26.0.1 (#135)

## v16.3.6 (2026-11-07)

### Fix

- match the API's wording for an organization being set up (PRA-576)
- say organization, not workspace, in bootstrap errors (PRA-576)

## v16.3.5 (2026-11-07)

### Fix

- **providers**: print the API's refusal when installing a provider with no published version
- **deps**: update pragmatiks-sdk to v26.0.0 (#132)

## v16.3.4 (2026-11-07)

### Fix

- **providers**: preview the stored version when installing a failed installation again

## v16.3.3 (2026-11-07)

### Fix

- **providers**: report the latest status read and show an operation only while it runs
- **deps**: update pragmatiks-sdk to v25.2.0 (#129)
- **deps**: update pragmatiks-sdk to v25.1.1 (#128)

## v16.3.2 (2026-11-07)

### Fix

- **deps**: update pragmatiks-sdk to v25.1.0 (#126)
- **deps**: update pragmatiks-sdk to v25.0.0 (#125)

### Refactor

- **providers**: drop the leading underscore from read_changelog
- **providers**: move the publish flow into its own module

## v16.3.1 (2026-11-06)

### Fix

- drop the released teardown wording

## v16.3.0 (2026-11-05)

### Feat

- show the translating installation state as Translating (PRA-512)

### Fix

- **deps**: update pragmatiks-sdk to v24.1.0 (#122)

## v16.2.0 (2026-11-05)

### Feat

- label the draining and swapping installation states and show the provider blocker (PRA-512)

### Fix

- **deps**: update pragmatiks-sdk to v24.0.0 (#120)
- **deps**: update pragmatiks-sdk to v23.1.0 (#119)

## v16.1.1 (2026-11-05)

### Fix

- drop the dead downgrade version-chain hint

## v16.1.0 (2026-11-05)

### Feat

- show the provider version in resources describe

## v16.0.1 (2026-11-03)

### Fix

- **deps**: update pragmatiks-sdk to v23.0.0 (#115)

## v16.0.0 (2026-11-02)

### Feat

- remove the pragma ops dead-letter commands (PRA-505C)

### Fix

- **deps**: update pragmatiks-sdk to v22.0.1 (#113)
- **deps**: update pragmatiks-sdk to v22.0.0 (#112)

## v15.1.0 (2026-11-01)

### Feat

- **resources**: label dependents a delete fails
- **resources**: show blockers and health in describe

### Fix

- **deps**: update pragmatiks-sdk to v21.1.0 (#110)
- **deps**: update pragmatiks-sdk to v21.0.0 (#108)

### Refactor

- **resources**: tidy the describe health helpers

## v15.0.0 (2026-11-01)

### BREAKING CHANGE

- pragma ops dead-letter retry is removed; Pragmatiks no longer retries a dead-letter event.

### Feat

- **resources**: show a queued apply and the running operation, and send --draft as a draft (PRA-500)
- delete the ops dead-letter retry command (PRA-500)

### Fix

- **deps**: update pragmatiks-sdk to v20.0.0 (#107)

## v14.0.3 (2026-10-30)

### Fix

- print the API's refusal when an uninstall conflicts (PRA-511)

## v14.0.2 (2026-10-30)

### Fix

- show each provider version's package and wheel digest in the versions table (PRA-470)

## v14.0.1 (2026-10-29)

### Fix

- say provider operations are queued, not done (PRA-829)

## v14.0.0 (2026-10-28)

### BREAKING CHANGE

- `pragma providers status`, `pragma providers deploy`
and `--upgrade-policy` are removed with the API behind them.

### Feat

- providers history and installation states (PRA-510)

### Fix

- **deps**: update pragmatiks-sdk to v19.0.0 (#99)

## v13.1.0 (2026-10-23)

### Feat

- **providers**: publish prints its operation id and version record with -o json|yaml (#96)

## v13.0.0 (2026-10-18)

### BREAKING CHANGE

- publish needs a hub that answers declarations with
wheel_upload; the API no longer accepts wheel uploads.

### Feat

- **providers**: publish uploads a renamed wheel straight to storage

### Fix

- **deps**: update pragmatiks-sdk to v18.0.0 (#88)

## v12.0.0 (2026-10-15)

### BREAKING CHANGE

- progress output moved to stderr, the 'pending' version
status is gone, and losing the admission watch exits 3 instead of 1.

### Feat

- **providers**: publish declares the version, then uploads the wheel

### Fix

- **deps**: update pragmatiks-sdk to v17.0.1 (#85)
- **deps**: update pragmatiks-sdk to v17.0.0 (#84)

## v11.1.1 (2026-10-09)

### Fix

- **cli**: ignore a closed login callback connection (#83)

## v11.1.0 (2026-10-09)

### Feat

- **cli**: consistent exit codes and stderr errors, workspace-aware provider publish (#82)

## v11.0.0 (2026-10-06)

### BREAKING CHANGE

- pragma providers publish drops --version and no longer
reads [tool.pragma] from pyproject.toml; the version comes from the
wheel, and the catalog description and tags from [project].description
and [project].keywords. It needs a Pragmatiks API that admits published
wheels.

### Feat

- **providers**: wait for admission on publish and list a provider's versions

### Fix

- **deps**: update pragmatiks-sdk to v16.0.0 (#80)
- **deps**: update pragmatiks-sdk to v15.0.0 (#79)

## v10.0.1 (2026-10-01)

### Fix

- **providers**: drop test-suite hints from providers init
- **deps**: update pragmatiks-sdk to v14.0.0 (#77)

## v10.0.0 (2026-09-01)

### BREAKING CHANGE

- requires pragmatiks-sdk >= 13.0.0, whose wait_deleted
raises on a first-poll 404 instead of returning.

### Feat

- **resources**: settle delete --wait on the deleted lifecycle phase

### Fix

- **deps**: update pragmatiks-sdk to v13.0.0 (#76)

## v9.0.1 (2026-08-28)

### Fix

- deactivate timeout guidance no longer advises a re-run the API refuses mid-teardown

## v9.0.0 (2026-08-28)

### BREAKING CHANGE

- a delete without --wait now prints 'Deleting <id> ...' and
returns immediately; 'Deleted <id>' is only printed after a successful --wait.
Requires pragmatiks-sdk >=12.0.0.

### Feat

- delete/deactivate --wait, --wait-timeout, --dry-run with cascade impact and progress

### Fix

- **deps**: update pragmatiks-sdk to v12.0.0 (#74)

## v8.1.0 (2026-08-17)

### Feat

- **resources**: --wait flag on deactivate

### Fix

- **ci**: pin setup-uv to v9.0.0

## v8.0.1 (2026-08-07)

### Fix

- **resources**: drop dead not_ready_dependencies error branch

## v8.0.0 (2026-07-24)

### Feat

- move projects commands to ID-based identity

### Fix

- **deps**: update pragmatiks-sdk to v11.0.0 (#73)

## v7.0.1 (2026-07-23)

### Fix

- **deps**: update pragmatiks-sdk to v10.0.0 (#72)

## v7.0.0 (2026-07-22)

### BREAKING CHANGE

- pragma providers install no longer accepts
--resource-tier, and installed-provider output no longer carries a
tier column or field.

### Feat

- remove the --resource-tier install option

### Fix

- **deps**: update pragmatiks-sdk to v9.0.1 (#71)

## v6.0.2 (2026-07-22)

### Fix

- **ci**: release on automated sdk updates

## v6.0.1 (2026-07-22)

### Fix

- extract provider schemas in the provider's own environment (PRA-472)

## v6.0.0 (2026-07-20)

### BREAKING CHANGE

- the `pragma tasks` and `pragma settings` command
groups are removed. Use the web surface for agent task inspection;
organization LLM settings no longer exist.

### Feat

- remove retired agent, task, and LLM-settings commands

## v5.0.1 (2026-07-20)

### Fix

- **auth**: honor top-level context on login/logout/whoami; reject expired tokens

## v5.0.0 (2026-07-19)

### BREAKING CHANGE

- the legacy URL-based publish flags (--wheel-url,
--sha256) are removed along with client-side sha256 hashing; the wheel
registry is API-hosted (pragmatiks-sdk>=6.0.0). The repo's test suite
is removed by policy: verification is e2e-first in pragma-os; per-repo
suites will be designed separately.

### Feat

- publish wheels through the SDK, add auth token command

## v4.1.2 (2026-05-15)

### Refactor

- switch extract_schemas import path (#63)

## v4.1.1 (2026-05-11)

### Fix

- harden pragma plugin discovery against plugin-plugin collisions

## v4.1.0 (2026-05-11)

### Feat

- add pragma command plugin discovery and pragmatiks-lint subcommand

## v4.0.0 (2026-05-07)

### BREAKING CHANGE

- pragma providers publish is removed. Publishers
must now build and upload the wheel themselves (uv build +
uv publish, twine, ...) and call pragma providers register with the
resulting URL.

### Feat

- replace providers publish with providers register (PRA-381) (#56)

## v3.0.0 (2026-05-05)

### BREAKING CHANGE

- 'pragma providers publish' drops --version, --org,
and --wait flags. Version is read from pyproject.toml's
[project].version; the publishing organization is auto-resolved
from the authenticated user; publishing is fully synchronous.

### Feat

- migrate provider publish to wheel-based SDK (#55)

## v2.1.0 (2026-04-25)

### Feat

- add read-only task commands

## v2.0.1 (2026-04-25)

### Fix

- **ci**: detect new commitizen no-commits output (#50)

## v2.0.0 (2026-04-25)

### Refactor

- **cli**: align with PRA-369 SDK and API changes (#49)

## v1.2.0 (2026-04-20)

### Feat

- **cli**: show generic message on organization bootstrap 503 (#46)

## v1.1.0 (2026-04-16)

### Feat

- **cli**: add settings and LLM provider commands (#45)

## v1.0.0 (2026-04-16)

### Feat

- **cli**: project-scoped resource commands and projects subcommand (#42)

## v0.29.0 (2026-04-04)

### Feat

- cascade to providers after CLI publish

## v0.28.0 (2026-04-03)

### Feat

- pass icon_url from pyproject.toml to publish

## v0.27.6 (2026-04-03)

### Fix

- use org_slug from JWT instead of org name for provider namespace

## v0.27.5 (2026-03-25)

### Fix

- **ci**: pull --rebase before push and fix update-sdk auto-merge

## v0.27.4 (2026-03-19)

### Fix

- resolve E2E testing bugs (PRA-262, PRA-263, PRA-264) (#35)

## v0.27.3 (2026-03-19)

### Refactor

- simplify _apply_tags to use API PATCH semantics (#34)

## v0.27.2 (2026-03-18)

### Fix

- add error handling for get 404 and preserve lifecycle state in tags (#32)

## v0.27.1 (2026-03-18)

### Fix

- require org/provider/resource/name format for resource IDs (#30)

## v0.27.0 (2026-03-17)

### Feat

- add organizations command group with list and cleanup (#28)

## v0.26.0 (2026-03-16)

### Feat

- use provider/resource/name format for resource IDs (#27)

## v0.25.3 (2026-03-16)

### Fix

- use PyPI JSON API for version availability polling (#25)

## v0.25.2 (2026-03-16)

### Fix

- unset VIRTUAL_ENV in ty pre-commit hook (#24)

## v0.25.1 (2026-03-16)

### Fix

- add PyPI availability polling to update-sdk workflow (#23)

## v0.25.0 (2026-03-16)

### Feat

- add pragma resources deactivate command (#22)

## v0.24.0 (2026-03-16)

### Feat

- add --config and --config-file to providers install (#20)

## v0.23.1 (2026-03-08)

### Refactor

- update CLI for SDK 0.27.0 renames (PRA-253) (#18)

## v0.23.0 (2026-03-06)

### Feat

- auto-detect version and org in publish command

## v0.22.1 (2026-03-06)

### Refactor

- read provider name from [tool.pragma].provider (#17)

## v0.22.0 (2026-03-06)

### Feat

- add provider downgrade command (PRA-226) (#16)

## v0.21.1 (2026-03-04)

### Fix

- **deps**: update pragmatiks-sdk to v0.26.0
- **deps**: update pragmatiks-sdk to v0.25.0
- **deps**: update pragmatiks-sdk to v0.24.0

## v0.21.0 (2026-03-03)

### Feat

- add --reveal flag and schema-driven sensitive field display (PRA-227) (#15)

### Fix

- **deps**: update pragmatiks-sdk to v0.23.0

## v0.20.0 (2026-03-01)

### Feat

- show immutable indicator in resource describe output (PRA-225) (#14)

## v0.19.0 (2026-02-27)

### Feat

- send store metadata from pyproject.toml on publish (#13)

### Fix

- **deps**: update pragmatiks-sdk to v0.21.1

## v0.18.1 (2026-02-26)

### Refactor

- unify provider commands with org/name namespacing (#12)

## v0.18.0 (2026-02-24)

### Feat

- add store CLI commands and providers publish (#11)

### Fix

- **deps**: update pragmatiks-sdk to v0.20.0

## v0.17.0 (2026-02-23)

### Feat

- add WAITING and DELETING to CLI status display (#10)

### Fix

- **deps**: update pragmatiks-sdk to v0.19.0

## v0.16.1 (2026-02-07)

### Refactor

- add ty type checking to Taskfile check task

## v0.16.0 (2026-02-07)

### Feat

- support deleting resources from YAML files (#8)

## v0.15.1 (2026-01-31)

### Fix

- move httpx import to top of file

## v0.15.0 (2026-01-31)

### Feat

- add @path syntax support for pragma/file resources

### Fix

- **deps**: update pragmatiks-sdk to v0.18.0
- **deps**: update pragmatiks-sdk to v0.17.1

## v0.14.6 (2026-01-31)

### Fix

- **deps**: update pragmatiks-sdk to v0.17.0

## v0.14.5 (2026-01-29)

### Fix

- **ci**: trigger publish after SDK updates
- **deps**: update pragmatiks-sdk to v0.16.0

## v0.14.4 (2026-01-28)

### Fix

- **deps**: update pragmatiks-sdk to v0.15.6

## v0.14.3 (2026-01-25)

### Fix

- **deps**: update pragmatiks-sdk to v0.15.5

## v0.14.2 (2026-01-25)

### Fix

- **ci**: detect actual version change before publishing
- **deps**: update pragmatiks-sdk to v0.15.4

## v0.14.1 (2026-01-25)

### Fix

- **ci**: detect actual version change before publishing

## v0.14.0 (2026-01-25)

### Feat

- rename --pending to --draft and invert default behavior (#6)

## v0.13.0 (2026-01-23)

### Feat

- add pragma resources tags command (#5)

## v0.12.7 (2026-01-22)

### Fix

- update provider template URL to pragma-providers (#4)

## v0.12.6 (2026-01-20)

### Fix

- update to use ProviderStatus model from SDK

## v0.12.5 (2026-01-19)

### Fix

- auth login now uses current context by default

## v0.12.4 (2026-01-19)

### Fix

- add --auth-url flag and improve localhost auth URL handling

### Refactor

- use urlparse for precise localhost detection

## v0.12.3 (2026-01-19)

### Fix

- correct error messages to reference `pragma auth login`

## v0.12.2 (2026-01-18)

### Fix

- align code with pragma_sdk API models

## v0.12.1 (2026-01-18)

### Fix

- remove workspace-only uv sources for isolated rig worktree

## v0.12.0 (2026-01-16)

### Feat

- **cli**: add --output flag for structured JSON/YAML output

## v0.11.0 (2026-01-16)

### Feat

- Improve CLI UX with Rich tables and version flag

## v0.10.0 (2026-01-16)

### Feat

- Add describe command, resource types, and error message improvements

## v0.9.3 (2026-01-15)

### Refactor

- use BuildInfo for build status responses

## v0.9.2 (2026-01-15)

### Refactor

- hide internal details from provider output

## v0.9.1 (2026-01-15)

### Refactor

- simplify provider delete output

## v0.9.0 (2026-01-15)

### Feat

- add autocompletion for deploy command

## v0.8.1 (2026-01-15)

### Fix

- handle missing client in shell completions

## v0.8.0 (2026-01-15)

### Feat

- add provider autocomplete and update status display

## v0.7.0 (2026-01-15)

### Feat

- **cli**: simplify provider commands for declarative architecture

## v0.6.0 (2026-01-15)

### Feat

- **cli**: show user info in whoami command

## v0.5.3 (2026-01-15)

### Refactor

- **cli**: rename provider to providers for consistency

## v0.5.2 (2026-01-14)

### Fix

- **deps**: update pragmatiks-sdk to v0.6.0

## v0.5.1 (2026-01-14)

### Fix

- **deps**: update pragmatiks-sdk to v0.6.0

## v0.5.0 (2026-01-14)

### Feat

- **provider**: add list, rollback, status, and builds commands

### Fix

- **deps**: update pragmatiks-sdk to v0.5.0

## v0.4.1 (2026-01-14)

### Fix

- **ci**: use --no-sources for standalone SDK resolution

## v0.4.0 (2026-01-14)

### Feat

- add provider delete command with lifecycle cleanup

## v0.3.0 (2026-01-14)

### Feat

- add provider deploy command and use workspace SDK

## v0.2.3 (2026-01-13)

### Fix

- **provider**: pass context api_url to SDK client
- **deps**: update pragmatiks-sdk to v0.3.1

## v0.2.2 (2026-01-13)

### Fix

- add pypi environment for trusted publisher

## v0.2.1 (2026-01-13)

### Fix

- add module-name for uv_build to find pragma_cli

## v0.2.0 (2026-01-13)

### Feat

- add PyPI publishing and rename to pragmatiks-cli

### Fix

- **deps**: update pragmatiks-sdk to v0.2.1

## v0.1.0 (2025-01-13)

### Features

- Initial CLI package with resource management, provider scaffolding, and authentication
