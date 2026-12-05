# Lawgent Docker packaging

Dedicated Linux AMD64, CPU-only image for [WenzhuoXu/lawgent](https://github.com/WenzhuoXu/lawgent). This repository packages upstream source; it does not run an inference server. Python dependencies and compiled frontend assets are installed at build time. No private endpoint, model ID or credential is included in the image or build arguments.

## Portainer deployment

1. Wait for the first successful **Build, test and publish** run on `main`. The image is `ghcr.io/mrtcardiffuk/lawgent-docker:latest`.
2. Set the GHCR package visibility to public if anonymous pulls are wanted. A public source repository does not automatically make its package public. Alternatively configure a GHCR registry credential in Portainer with read-only package access.
3. Create a Docker Standalone stack in Portainer and paste `compose.yaml`. Add the variables from `.env.example` in Portainer's environment settings, replacing the generic placeholders there. Do not commit a populated environment file.
4. Set `OMLX_BASE_URL` to your remote inference server's URL **including `/v1`**, and `OMLX_API_KEY` to its API key. If your server deliberately has authentication disabled, supply a non-secret placeholder because the client requires a value. Set `OMLX_MODEL` to an exact model ID from that server.
5. Default binding is loopback. To reach it from your LAN, set `BIND_ADDRESS` to the NAS's LAN interface address. Browse to port **8010**. These upstream interfaces are not an authentication boundary; use a private network or an authenticated reverse proxy.

The stack uses a named `/data` volume, UID/GID 10001, a read-only image filesystem, writable `/tmp`, no added Linux capabilities, and a health check. New Docker named volumes inherit the image's ownership. If substituting a bind mount, pre-create it writable by UID/GID 10001. Back up `/data` before updates. This example targets standalone Docker Compose, not Swarm.

Environment credentials are runtime configuration and visible to Docker/Portainer administrators. Never put them in a Dockerfile, image build argument, repository secret intended for image baking, or screenshot of a stack. No custom GitHub secrets are required to build: publishing uses the short-lived `GITHUB_TOKEN`.

## Automatic source updates and security rebuilds

- Pull requests and pushes to `main` build the exact source SHA in `upstream.json`.
- Daily scheduled builds (04:17 UTC, Monday–Saturday) resolve upstream's default branch HEAD to an immutable 40-character SHA, then fetch and build that exact source revision. Sunday at 04:17 UTC performs the weekly security rebuild. Scheduled and manually dispatched builds pull fresh base images and bypass build cache, refreshing Python and OS dependencies. GitHub may delay schedules.
- Every build compiles the frontend, runs `pip check`, starts the image without network access, tests its dashboard, checks non-root/CPU-only operation, and checks persistence across restart.
- Trivy produces an advisory vulnerability report. Findings do **not** block publication; scanner failures and build/test failures do. Review the retained reports before adopting an image in a sensitive environment. A rebuild cannot fix vulnerabilities for which upstream has no patched dependency.
- Only passing trusted `main` builds publish. PRs never log in to GHCR or publish. The exact locally tested image is pushed; no untested second build is published.
- Tags are `latest` and `upstream-<12-character SHA>-build-<run ID>-<attempt>`. Source revision labels, packaging revision labels and the dependency inventory in `/opt/dependencies.txt` identify what was built. Each build's reports are retained for 30 days.
- Scheduled updates track upstream development HEAD automatically, not only releases. A failing update leaves the previously published `latest` intact. This is intentional automatic delivery, not a guarantee of application-level compatibility with every local model.
- Dependabot opens weekly updates for actions and base-image declarations. Actions are pinned to commit SHAs.

Schedules only run once the workflow is on the default branch; GitHub can disable schedules on inactive public repositories. Enable Actions and grant workflow package-write permission if organization policy restricts it. Monitor failed workflow notifications.

Portainer does not itself replace a running container when GHCR changes. Configure your own WUD trigger to redeploy this stack, or use Portainer's pull-and-redeploy option. No private WUD settings or credentials are supplied here. For controlled rollouts and rollback, set `IMAGE_TAG` to an immutable build tag (or pin an image digest) instead of `latest`, then redeploy. Restore the volume backup if upstream changed stored data incompatibly.

## Local build and validation

```sh
docker build --pull --platform linux/amd64 -t lawgent-test .
bash tests/smoke.sh lawgent-test
```

`UPSTREAM_REF` accepts a full source commit SHA only. Changing it is a build-time source selection, never a place for connection details. Node 24 compiles the UI; Python 3.11 runs the service. CPU PyTorch is installed from the CPU wheel index and constrained during dependency resolution. No CUDA runtime or GPU reservation is used. Runtime language-model inference goes to your external endpoint; no language-model weights are baked in.

The offline smoke test proves installation-free startup, static UI serving, CPU-only packages and writable persistent state. It does not prove a real inference request, tool loop, or every optional benchmark/document extension against your private server. Perform that deployment acceptance test using runtime-only configuration. Dataset downloads, legal-source retrieval and inference still require runtime networking.

## Upstream and licensing

Upstream source and its license notices are retained in the build. Lawgent is MIT licensed. Third-party libraries and system packages retain their respective licenses. This packaging repository is independent of upstream and does not imply endorsement.

## Lawgent remote inference profile

`MODEL_PROVIDER=openai` uses the SDK's deployment-only `OPENAI_BASE_URL`. By default both models use `OMLX_MODEL`. Optionally set `OMLX_FAST_MODEL`, `OMLX_FAST_BASE_URL` (including `/v1`) and `OMLX_FAST_API_KEY` in Portainer to route the fast tier independently. Empty values inherit the main model, SDK endpoint and credentials respectively. Lawgent calls **`/v1/responses`**, so the remote server must support Responses API streaming and the selected model's tool calls; a Chat Completions-only endpoint is insufficient. oMLX introduced Responses support in [v0.2.8](https://github.com/jundot/omlx/issues/138); use a current compatible server and validate an actual chat/tool turn before enabling automatic redeployment.

The packaging config uses UK jurisdiction, English and OSCOLA. Claude subscription background learning, hosted OpenAI web search/file search and the background Malaysian catalogue are disabled. Direct legal-source connectors remain available. The MCP registry is empty so startup cannot install arbitrary `npx` dependencies. Build-time patches enable the optional fast endpoint and put each configured main model first in the UI model list (including custom models). The build fails if the expected upstream code changes. Mocked client tests verify endpoint selection and fallback; offline HTTP tests verify distinct main/fast models, default selection and deduplication.

Graphviz, LibreOffice, Poppler, Tesseract, fonts, FFmpeg and WeasyPrint system libraries are baked in for common document operations. Optional D2/Mermaid rendering, external ppt-master skills, local embedding/RAG models, custom MCP servers and Claude Code subscription workflows are outside this remote-only profile. They are not silently installed at startup. Add any needed optional tools in a reviewed derived image, not a startup command. Some tools may report unavailable until their optional service or package is configured.

State, logs, outputs and caches persist in `/data`. Mount a writable configuration directory at `/config` and set `LEGAL_HELPER_CONFIG_DIR=/config` to manage your settings; keep secrets in runtime configuration. Legal outputs require human review; packaging does not change upstream's accuracy limitations.

Upstream's browser UI references Google Fonts (including Material Symbols). The container serves its compiled application scripts and styles locally, but the browser needs access to `fonts.googleapis.com` and `fonts.gstatic.com` for those fonts/icons. Offline startup does not imply a fully offline browser experience. No inference settings are sent to these font services by the packaging.

The image already starts through Tini. Do not add Compose `init: true`: some NAS hosts cannot execute Docker's injected init binary.

## Persistent configuration and first start

The image now creates missing editable files from bundled defaults at startup, without internet access. Existing files are never overwritten, even after an image upgrade. Startup fails with a clear error if a configuration filename is a directory or the configuration directory is not writable.

`compose.yaml` uses separate named `config` and `data` volumes. For a NAS, use `compose.nas.yaml`, which maps:

```text
/volume1/Docker/lawgent/config/ -> /config
/volume1/Docker/lawgent/data/   -> /data
```

Set `LAWGENT_ROOT` if your parent folder differs. Pre-create the two NAS folders and grant UID/GID **10001:10001** write access; the service remains non-root and does not recursively change NAS ownership. Do not mount an individual config file. The configuration directory must be writable for first-start initialization.

Generated files:

| File | Purpose |
| --- | --- |
| `config.yaml` | Provider defaults, jurisdiction, language, citations, verification and learning behaviour |
| `mcp.json` | External MCP server definitions; initially empty |
| `.env` | Optional runtime environment settings; initially comments only |
| `api_key` | Optional `KEY=value` credentials; initially comments only, mode 0600 |

`.env` is a hidden file and also created with mode 0600. Portainer variables remain supported and take precedence over `.env`; API credentials use process environment, then `api_key`, then `.env`. Never commit populated files. Image behaviour defaults for learning and hosted search now live in `config.yaml`, so they can be edited there unless explicitly overridden in Portainer. Output/state/log paths remain under `/data`.

Restart the container after edits. Changing the config does not retroactively replace settings saved on existing chats; start a new chat to use updated defaults. The main and fast-model connection settings still support environment overrides.

For existing stacks without a new mount, configuration is initialized in `/data/config`, keeping the image usable with the existing `/data` volume alone. To move to the recommended separate config mount, copy those files to the NAS `config/` folder first and set `LEGAL_HELPER_CONFIG_DIR=/config`. If you previously mounted `/opt/app/config.yaml`, copy that file into the new folder as `config.yaml` and remove the old file mount before upgrading. Back up data before changing data-volume mappings.

Application source, built-in skills, playbooks and domain packs stay in the image. They are not user configuration and continue updating with the image. Optional external skill locations can be specified with `LEGAL_HELPER_SKILL_ROOTS`; installing their dependencies is outside this base image. Merely listing a custom MCP command does not install it.


## Local LLM function calling and external MCP

For an OpenAI-compatible server without hosted tool discovery, add these entries
under the service's `environment` in Portainer:

```yaml
LEGAL_HELPER_DEFER_TOOLS: "0"
LEGAL_HELPER_AUTHOR_MCP: "1"
LEGAL_HELPER_MCP_ALLOWLIST: "search_rotation__search_web,search_rotation__fetch_url,national_archives__*"
LEGAL_HELPER_ENABLE_WEB_SEARCH: "0"
LEGAL_HELPER_ENABLE_WEB_FETCH: "0"
```

Register your existing HTTP MCP servers in `/config/mcp.json` (on the NAS,
`/volume1/Docker/lawgent/config/mcp.json`). Keep their exact server names consistent
with the qualified tool names above. The native MCP client still handles discovery,
authentication, schemas and calls. National Archives MCP supplies legislation,
not case law. No private endpoints, models or credentials belong in the image.

`LEGAL_HELPER_DEFER_TOOLS` defaults to `1`: upstream provider-native discovery is
unchanged. Setting it to `0` sends full function schemas directly, removes deferred
loading metadata and native tool-search entries, and adjusts the author prompt.
This increases request/context size. The server must support the existing OpenAI
Responses API and structured function calls; this is not a Chat Completions adapter.
`LEGAL_HELPER_AUTHOR_MCP` defaults to `0`; enabling it adds visible MCP functions to
the main author. Jurisdiction and domain-pack visibility still apply.

`LEGAL_HELPER_MCP_ALLOWLIST` is an additional, case-sensitive comma-separated glob
filter on qualified MCP names. Unset preserves upstream access; explicitly empty
allows none. `*` matches any sequence. Specialists must also pass their existing
skill `allowed_connectors` policy; the global list never grants a blocked skill
permission. To enable a particular specialist, deliberately configure its own
skill permissions too. A general-answer specialist does not inherit main-agent MCP
access. Existing separate fast-model URL/key/model settings are unchanged.

The changes are isolated in `container/local_compat.py` and
`container/patch_local_compat.py`, separately from configuration, model-list and
fast-endpoint patches. Each patch fails the build when an upstream anchor changes,
so scheduled updates cannot silently drop compatibility. Regression tests exercise
actual patched modules, MCP dispatch and permission intersections without network.
Live MCP/model acceptance must additionally be checked against your deployment;
CI fixtures alone do not prove source availability or model quality.

Use `compose.local.yaml` for the complete NAS stack with these settings enabled.
`HOST_PORT` defaults to 8010; set it to your existing published port if different.

For live acceptance, run `tests/live_local.py` inside the deployed container with
its existing runtime configuration (`docker exec -i CONTAINER python < tests/live_local.py`).
It makes real model/MCP calls for web search, page retrieval, UK legislation and
citation verification. Citation checking requires the quotation and primary-source
URL in retrieved evidence. It fails if the model does not execute the required
tools. Output contains check/tool names only. This test is opt-in and never runs
in public CI or embeds deployment credentials. Review the answer quality as well;
passing tool execution is not a guarantee of legal accuracy.
