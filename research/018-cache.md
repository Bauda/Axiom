# 018 · No prompt reuse can still leave gigabytes of cached state

**15 December 2026** · [Measurements](018-cache.json) · [Probe](../bench/prompt_cache.py) · [Worker defaults](../eval/local.py)

During [014](014-results.md), the server recorded zero cached tokens in every request, yet peak working set grew to 8.20 GiB. The [pinned server documentation](https://github.com/ggml-org/llama.cpp/blob/b13335/tools/server/README.md) lists a separate 8,192 MiB host cache and optional retention of idle slots. I tested whether that setting could explain growth on this machine.

## Controlled comparison

Run `python -m bench.prompt_cache SERVER MODEL --requests 48 --order ABBA` on Windows with the [local model and Vulkan build](003-results.md). Each letter starts a fresh authenticated loopback worker with one 8,192-token slot. Both conditions disable prompt reuse at the server and request level. A leaves the old RAM policy in effect. B adds `--cache-ram 0 --no-cache-idle-slots`. The output is constrained to one digit. Each worker receives the same greeting followed by 48 requests with different early tokens and long, repeated suffixes. The working set numbers are process high-water marks from Windows, in MiB.

| Worker | After greeting | After 1 | After 24 | After 48 | Seconds for 48 requests |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2892.74 | 2924.99 | 4559.48 | 6263.07 | 10.746 |
| B | 2892.66 | 2923.64 | 2925.98 | 2925.98 | 9.812 |
| B | 2892.68 | 2921.00 | 2924.68 | 2924.68 | 9.941 |
| A | 2892.83 | 2924.34 | 4558.96 | 6262.58 | 10.772 |

Each run used 24,182 prompt and 96 completion tokens excluding the greeting. Every answer passed the exact check. The four answer digests matched and the server charged zero cached tokens in every case. The mean final peak fell **53.3%**, saving 3.26 GiB per worker on this probe. With two starts per condition, these are descriptive measurements. They cannot establish output equivalence for unconstrained requests or predict speed on a different server, cache workload or host. The comparison applied both flags together.

New workers use the bounded configuration. The 007, 008 and 014 reproduction policies retain their historical flags. Use the original published commits for exact provenance of any earlier study. The 014 outcomes stand as recorded.
