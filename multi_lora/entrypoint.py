#!/usr/bin/env python3
"""Lingee-OCR v1.1 all-in-one entrypoint.

Follows the official OXR docker/allinone_entrypoint.py: configuration, service commands, plugin installation,
readiness probes and shutdown all call its functions, with its arguments unchanged. Two additions:
  1. vLLM is started three times, for the text / formula / table weights, with the official arguments; only the
     port and the GPU memory share differ (started one after another);
  2. the router route_proxy.py listens on the official vLLM port (VLLM_PORT), so the parsing API is unchanged.
D-FINE, the parsing API and `allinone_entrypoint.py --healthcheck` are the official ones (the health check reaches
the router, which forwards /v1/models to the text weights).

Environment: the official variables (MODEL_PATH = text weights; the vLLM plugin and the D-FINE weights are taken
from it as well) plus
  LG2_FORMULA_MODEL, LG2_TABLE_MODEL: formula / table weight directories;
  LG2_GPU_UTIL: GPU memory share per vLLM (default 0.25, 0.75 in total; the official single server uses 0.70);
  LG2_PORTS: HTTP ports of the three vLLM servers (default 18531,18532,18533);
  LG2_INTERNAL_PORTS: start of each vLLM's internal ports (vLLM reads VLLM_PORT and searches upwards for free
    ports; default 18700,18800,18900, so that VLLM_PORT stays free for the router).
  python entrypoint.py [--print]   # --print only prints the commands, nothing is started
"""
from __future__ import annotations

import asyncio
import dataclasses
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.environ.get("OXR_APP_ROOT", "/app")) / "docker"))
import allinone_entrypoint as A  # noqa: E402

HERE = Path(__file__).resolve().parent
LOGGER = logging.getLogger("lingee2")


def plan(cfg: A.AllInOneConfig):
    util = float(os.environ.get("LG2_GPU_UTIL", "0.25"))
    ports = [int(p) for p in os.environ.get("LG2_PORTS", "18531,18532,18533").split(",")]
    internal = [p for p in os.environ.get("LG2_INTERNAL_PORTS", "18700,18800,18900").split(",")]
    models = [("page", cfg.model_name), ("formula", os.environ["LG2_FORMULA_MODEL"]), ("table", os.environ["LG2_TABLE_MODEL"])]
    if len(ports) != 3 or len(internal) != 3 or cfg.vllm_port in ports:
        raise ValueError(f"bad LG2_PORTS / LG2_INTERNAL_PORTS: {ports} {internal} (VLLM_PORT {cfg.vllm_port})")
    out = []
    for (name, path), port, iport in zip(models, ports, internal):
        if not (Path(path) / "model.safetensors").is_file():
            raise ValueError(f"{name}: no model.safetensors in {path}")
        c = dataclasses.replace(cfg, model_name=path, vllm_port=port, gpu_memory_utilization=util)
        env = c.vllm_env()
        env["VLLM_PORT"] = iport
        out.append((name, c, env))
    return out


def router_env(cfg, backends):
    env = dict(os.environ)
    env["LG2_PORT"] = str(cfg.vllm_port)
    for name, c, _ in backends:
        env[f"LG2_{name.upper()}_URL"] = f"http://127.0.0.1:{c.vllm_port}"
    return env


async def run(cfg: A.AllInOneConfig) -> int:
    stop = asyncio.Event()
    A._install_signal_handlers(stop)
    procs: list[A.ManagedProcess] = []
    try:
        backends = plan(cfg)
        await A._prepare_plugin(cfg, procs, stop)
        async with A.httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
            dfine = await A._start_process("D-FINE", cfg.dfine_command(), cfg.dfine_env())
            procs.append(dfine)
            await A._wait_for_http(client, "D-FINE", f"{cfg.dfine_url}/health", procs, stop, cfg.startup_timeout)
            for name, c, env in backends:
                p = await A._start_process(f"vLLM-{name}", c.vllm_command(), env)
                procs.append(p)
                await A._wait_for_http(client, "vLLM", f"{c.vllm_url}/models", procs, stop,
                                       cfg.startup_timeout, cfg.served_model_name)
                LOGGER.info("vLLM-%s ready on %s: %s", name, c.vllm_port, c.model_name)
            r = await A._start_process("router", [sys.executable, str(HERE / "route_proxy.py")], router_env(cfg, backends))
            procs.append(r)
            await A._wait_for_http(client, "vLLM", f"{cfg.vllm_url}/models", procs, stop,
                                   cfg.startup_timeout, cfg.served_model_name)
            api = await A._start_process("OXR API", cfg.api_command(), cfg.api_env())
            procs.append(api)
            await A._wait_for_http(client, "OXR API", f"{cfg.api_url}/docs", procs, stop, cfg.startup_timeout)
        LOGGER.info("all services are ready; OXR API is listening on %s:%s", cfg.api_host, cfg.api_port)
        # Same as the official _run from here on: exit when any service exits
        wait_tasks = {asyncio.create_task(item.process.wait()): item for item in procs}
        stop_task = asyncio.create_task(stop.wait())
        done, pending = await asyncio.wait([*wait_tasks, stop_task], return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        if stop_task in done:
            return 0
        exited_task = next(task for task in done if task in wait_tasks)
        LOGGER.error("%s exited unexpectedly with code %s", wait_tasks[exited_task].name, exited_task.result())
        return exited_task.result() or 1
    except (InterruptedError, KeyboardInterrupt):
        return 0
    except Exception:
        LOGGER.exception("lingee2 startup failed")
        return 1
    finally:
        await A._shutdown_processes(procs, cfg.shutdown_timeout)


def main() -> int:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        cfg = A.AllInOneConfig.from_env()
        backends = plan(cfg)
    except ValueError as exc:
        LOGGER.error("invalid configuration: %s", exc)
        return 2
    if "--print" in sys.argv[1:]:
        for name, c, env in backends:
            print(f"[vLLM-{name}] VLLM_PORT={env['VLLM_PORT']} VLLM_PLUGINS={env.get('VLLM_PLUGINS')}\n  " + " ".join(c.vllm_command()))
        renv = router_env(cfg, backends)
        print("[router] " + " ".join(f"{k}={renv[k]}" for k in sorted(renv) if k.startswith("LG2_") and k.endswith(("URL", "PORT"))))
        print("[OXR API] " + " ".join(cfg.api_command()))
        print("[D-FINE] " + " ".join(cfg.dfine_command()) + f"  MODEL_PATH={cfg.dfine_env()['MODEL_PATH']}")
        return 0
    return asyncio.run(run(cfg))


if __name__ == "__main__":
    raise SystemExit(main())
