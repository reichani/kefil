# SPDX-License-Identifier: Apache-2.0
"""Human-readable execution state. No risk decisions and no simulated progress."""
from __future__ import annotations

import os
import re
import sys
import uuid
from datetime import datetime, timezone

STAGES = {
    "identify": ("Read PR and recognise the agent", "PR'ı oku ve ajanı tanı"),
    "history": ("Read previous PRs and check data", "Geçmiş PR'ları oku ve veriyi kontrol et"),
    "read": ("Read previous PRs", "Geçmiş PR'ları oku"),
    "map": ("Match work to agents", "İşleri ajanlarla eşleştir"),
    "measure": ("Calculate evidence and data coverage", "Performans kanıtını ve veri kapsamını hesapla"),
    "changes": ("Inspect the changed files", "Değiştirilen dosyaları incele"),
    "dependencies": ("Check new dependencies", "Yeni bağımlılıkları kontrol et"),
    "decision": ("Calculate the review recommendation", "İnceleme önerisini hesapla"),
    "deliver": ("Show or publish the result", "Sonucu göster veya yayımla"),
    "discover": ("Find repositories to inspect", "İncelenecek depoları bul"),
    "scan": ("Inspect repositories for agent work", "Depolarda ajan çalışmalarını incele"),
    "check": ("Check agent and cause declarations", "Ajan ve neden bildirimlerini kontrol et"),
}
PLANS = {
    "pr": ("identify", "history", "changes", "dependencies", "decision", "deliver"),
    "channels": ("read", "map", "measure", "deliver"),
    "report": ("read", "map", "measure", "deliver"),
    "map": ("read", "map", "measure", "deliver"),
    "scan": ("discover", "scan", "deliver"),
    "check": ("check",),
}
STATES = {
    "pending": ("○ Not started", "○ Başlamadı"), "running": ("⏳ In progress", "⏳ Sürüyor"),
    "done": ("✓ Completed", "✓ Tamamlandı"), "skipped": ("– Skipped", "– Atlandı"),
    "warning": ("⚠ Completed with a warning", "⚠ Uyarıyla tamamlandı"),
    "failed": ("✗ Could not complete", "✗ Tamamlanamadı"),
    "not_run": ("– Not run", "– Çalıştırılmadı"),
}
OUTCOMES = {
    "working": ("Analysis is running. No decision yet.", "Analiz sürüyor. Henüz karar yok."),
    "complete": ("Execution finished. Read the result; this is not approval.", "Çalışma tamamlandı. Sonucu inceleyin; bu onay değildir."),
    "error": ("Execution could not finish. No new decision; review manually.", "Çalışma tamamlanamadı. Yeni karar yok; elle inceleyin."),
    "skipped": ("Not identified as agent work; no rating was calculated.", "Ajan işi olarak tanınmadı; derece hesaplanmadı."),
    "BLOCK": ("Do not merge: resolve the blocking finding.", "Birleştirmeyin: engelleyici bulguyu çözün."),
    "HUMAN_REVIEW_REQUIRED": ("Human review required; no rating.", "İnsan incelemesi gerekli; derece yok."),
    "STRICT_HUMAN_GATE": ("Strict human review required.", "Sıkı insan incelemesi gerekli."),
    "STANDARD_REVIEW": ("Standard human review recommended.", "Standart insan incelemesi öneriliyor."),
    "LIGHT_REVIEW": ("Light human review recommended; not automatic approval.", "Hafif insan incelemesi öneriliyor; otomatik onay değil."),
}


class ProcessStatus:
    def __init__(self, command, langs=("en",), quiet=False):
        self.langs = langs
        self.steps = dict.fromkeys(PLANS[command], "pending")
        self.details = {}
        self.outcome = "working"
        self.current = None
        self.publish = None
        self.quiet = quiet
        self.run_id = os.environ.get("GITHUB_RUN_ID", "")
        attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
        job = re.sub(r"[^a-zA-Z0-9_-]", "-", os.environ.get("GITHUB_JOB", "rate"))[:48]
        identity = f"{self.run_id}-{attempt}-{job}" if self.run_id.isdigit() and attempt.isdigit() else uuid.uuid4().hex
        self.marker = f"<!-- kefil:process-status:{identity} -->"
        self.ref = ""
        self.run_link = ""

    def _emit(self, key):
        if not self.quiet:
            i = 1 if self.langs[0] == "tr" else 0
            print(f"Kefil [{list(self.steps).index(key)+1}/{len(self.steps)}] {STAGES[key][i]} — {STATES[self.steps[key]][i]}",
                  file=sys.stderr, flush=True)

    def start(self, key):
        self.steps[key] = "running"
        self.current = key
        self._emit(key)
        if self.publish:
            self.publish(self.render(live=True))

    def end(self, key, state="done", detail=None):
        self.steps[key] = state
        if detail:
            self.details[key] = detail
        self.current = None
        self._emit(key)

    def finalize(self, outcome=None, failed=False):
        if failed and self.current:
            self.end(self.current, "failed")
        for key, state in self.steps.items():
            if state in ("pending", "running"):
                self.steps[key] = "not_run"
        self.outcome = outcome or ("error" if failed else "complete")
        if self.publish:
            self.publish(self.render(live=True))

    def render(self, live=False, include_delivery=True):
        sections = [self.marker] if live else []
        for lang in self.langs:
            i = 1 if lang == "tr" else 0
            lines = ["### Kefil — çalışma durumu" if i else "### Kefil — process status", "",
                     OUTCOMES[self.outcome][i], ""]
            for key, state in self.steps.items():
                if include_delivery or key != "deliver":
                    detail = f" — {self.details[key][i]}" if key in self.details else ""
                    lines.append(f"- **{STAGES[key][i]}:** {STATES[state][i]}{detail}")
            if live:
                date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                lines += ["", f"{'Son güncelleme' if i else 'Last update'}: {date}."]
                if self.outcome == "working":
                    lines.append("Çalışma iptal edilirse bu durum ilerlemeyebilir; GitHub Actions kaydını kontrol edin."
                                 if i else "If the run is cancelled this status may stop updating; check the GitHub Actions run.")
            if self.ref:
                lines.append(f"PR head: `{self.ref}`")
            if self.run_link:
                lines.append(f"[GitHub Actions #{self.run_id}]({self.run_link})")
            sections += lines + [""]
        return "\n".join(sections)

    def set_head(self, sha):
        if isinstance(sha, str) and re.fullmatch(r"[0-9a-fA-F]{7,64}", sha):
            self.ref = sha[:12]

    def set_run_link(self, repo):
        server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        if re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]+)?", server) and self.run_id.isdigit() and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            self.run_link = f"{server}/{repo}/actions/runs/{self.run_id}"
