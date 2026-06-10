"""
Data providers voor de collector.

Dit is de kern van de 'vervangbaarheid' uit het requirements-document:
beide providers leveren EXACT dezelfde datavorm op (zelfde dict-velden), dus de
rest van de applicatie (collector-loop, database, API, frontend) merkt geen
verschil. Wil je later echte data? Zet DATA_MODE=real en de MockProvider wordt
1-op-1 vervangen door de RealProvider. Niets anders verandert.

Interface die beide providers implementeren:
    get_host_metrics()      -> {"cpu_percent", "memory_percent", "disk_percent"}
    get_container_metrics() -> [ {"name","cpu_percent","memory_mb","status"}, ... ]
"""

import os
import math
import random


# ---------------------------------------------------------------------------
# REAL: leest echte metrics van de host (psutil) en de containers (Docker API).
# Wordt gebruikt zodra je echte infrastructuur hebt (DATA_MODE=real).
# ---------------------------------------------------------------------------
class RealProvider:
    def __init__(self):
        # Imports staan bewust hier, zodat mock-modus geen Docker-socket of
        # psutil nodig heeft.
        import psutil
        import docker

        self.psutil = psutil
        self.docker_client = docker.from_env()

    def get_host_metrics(self):
        return {
            "cpu_percent": self.psutil.cpu_percent(interval=1),
            "memory_percent": self.psutil.virtual_memory().percent,
            "disk_percent": self.psutil.disk_usage("/").percent,
        }

    @staticmethod
    def _cpu_percent(stats):
        try:
            cpu_delta = (
                stats["cpu_stats"]["cpu_usage"]["total_usage"]
                - stats["precpu_stats"]["cpu_usage"]["total_usage"]
            )
            system_delta = (
                stats["cpu_stats"]["system_cpu_usage"]
                - stats["precpu_stats"]["system_cpu_usage"]
            )
            online = stats["cpu_stats"].get("online_cpus", 1)
            if system_delta > 0 and cpu_delta > 0:
                return round((cpu_delta / system_delta) * online * 100.0, 2)
        except (KeyError, TypeError, ZeroDivisionError):
            pass
        return 0.0

    def get_container_metrics(self):
        results = []
        for c in self.docker_client.containers.list(all=True):
            try:
                if c.status == "running":
                    stats = c.stats(stream=False)
                    mem = stats.get("memory_stats", {}).get("usage", 0)
                    results.append({
                        "name": c.name,
                        "cpu_percent": self._cpu_percent(stats),
                        "memory_mb": round(mem / (1024 * 1024), 2),
                        "status": c.status,
                    })
                else:
                    results.append({"name": c.name, "cpu_percent": 0.0,
                                    "memory_mb": 0.0, "status": c.status})
            except Exception:  # noqa: BLE001
                pass
        return results


# ---------------------------------------------------------------------------
# MOCK: genereert realistische, schommelende synthetische metrics.
# Gebruikt omdat de echte CS1/CS2-databron niet beschikbaar is (zie
# requirements-document, scope-beslissing 1.2).
# ---------------------------------------------------------------------------
class MockProvider:
    # De containers die we 'monitoren': de 4 echte services van deze app +
    # een paar gesimuleerde diensten van The Knowledge Hub.
    CONTAINERS = [
        ("frontend", 6, 90),
        ("api", 4, 70),
        ("collector", 3, 55),
        ("db", 8, 180),
        ("catalog-service", 5, 120),
        ("reservation-api", 4, 95),
        ("auth-proxy", 2, 60),
    ]

    def __init__(self):
        # Scenario: 'auto' (af en toe vanzelf een event), 'normal', 'high_load',
        # of 'container_down'. Instelbaar via DEMO_SCENARIO.
        self.scenario = os.getenv("DEMO_SCENARIO", "auto").lower()
        self._tick = 0
        # State voor automatische events.
        self._spike_ticks = 0
        self._down_container = None
        self._down_ticks = 0

    def _advance_auto_events(self):
        """In 'auto'-modus af en toe vanzelf een piek of een container down,
        zodat er tijdens je demo iets te zien is zonder dat je iets hoeft te doen."""
        if self.scenario != "auto":
            return
        # Lopende events aftellen.
        if self._spike_ticks > 0:
            self._spike_ticks -= 1
        if self._down_ticks > 0:
            self._down_ticks -= 1
            if self._down_ticks == 0:
                self._down_container = None
        # Nieuwe events met kleine kans.
        if self._spike_ticks == 0 and random.random() < 0.12:
            self._spike_ticks = random.randint(2, 4)        # piek van een paar metingen
        if self._down_container is None and random.random() < 0.06:
            self._down_container = random.choice(
                ["catalog-service", "reservation-api", "auth-proxy"]
            )
            self._down_ticks = random.randint(2, 4)

    def _host_is_high(self):
        return self.scenario == "high_load" or self._spike_ticks > 0

    @staticmethod
    def _wave(base, amp, t, phase=0.0):
        """Gladde sinus + ruis -> ziet er organisch uit i.p.v. willekeurig gehak."""
        value = base + amp * math.sin((t / 6.0) + phase) + random.uniform(-amp / 3, amp / 3)
        return round(max(0.0, min(100.0, value)), 1)

    def get_host_metrics(self):
        self._tick += 1
        self._advance_auto_events()
        t = self._tick
        if self._host_is_high():
            cpu = self._wave(82, 10, t)
            mem = self._wave(78, 6, t, phase=1.0)
        else:
            cpu = self._wave(28, 14, t)
            mem = self._wave(52, 8, t, phase=1.0)
        # Schijf vult langzaam, met heel weinig ruis.
        disk = round(min(95.0, 61 + (t * 0.02) + random.uniform(-0.3, 0.3)), 1)
        return {"cpu_percent": cpu, "memory_percent": mem, "disk_percent": disk}

    def get_container_metrics(self):
        results = []
        forced_down = "reservation-api" if self.scenario == "container_down" else None
        for name, cpu_base, mem_base in self.CONTAINERS:
            is_down = name in (forced_down, self._down_container)
            if is_down:
                results.append({"name": name, "cpu_percent": 0.0,
                                "memory_mb": 0.0, "status": "exited"})
                continue
            extra = 30 if self._host_is_high() and name in ("frontend", "api") else 0
            cpu = round(max(0.0, cpu_base + extra
                            + random.uniform(-cpu_base / 2, cpu_base / 2)), 1)
            mem = round(mem_base + random.uniform(-mem_base * 0.1, mem_base * 0.1), 1)
            results.append({"name": name, "cpu_percent": cpu,
                            "memory_mb": mem, "status": "running"})
        return results


def get_provider():
    """Fabrieksfunctie: kiest de provider op basis van DATA_MODE (default: mock)."""
    mode = os.getenv("DATA_MODE", "mock").lower()
    if mode == "real":
        return RealProvider()
    return MockProvider()
