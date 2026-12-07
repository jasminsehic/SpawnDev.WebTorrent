#!/usr/bin/env python3
"""Prove the BEP 21 regression tests detect removal of each corresponding fix."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "PlaywrightMultiTest/PlaywrightMultiTest.csproj"

def red_check(name, path, mutate):
    file = ROOT / path
    original = file.read_text(encoding="utf-8-sig")
    mutated = mutate(original)
    if mutated == original:
        raise RuntimeError(f"{name}: mutation did not change {path}")
    try:
        file.write_text(mutated, encoding="utf-8")
        command = [
            "dotnet", "test", PROJECT, "--configuration", "Release",
            "--no-restore", "--filter", f"FullyQualifiedName~{name}",
            "--logger", "console;verbosity=normal",
        ]
        result = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        output = result.stdout
        if result.returncode == 0:
            raise RuntimeError(f"{name}: test passed after its fix was removed")
        if name not in output or "Test Run Failed" not in output:
            raise RuntimeError(f"{name}: run failed for a reason other than the expected test failure\n{output[-6000:]}")
        print(f"RED CHECK PASSED: {name}")
    finally:
        file.write_text(original, encoding="utf-8")

def replace_once(text, old, new, name):
    if old not in text:
        raise RuntimeError(f"{name}: mutation target not found")
    return text.replace(old, new, 1)

red_check(
    "Bep21_MagnetWithoutMetadataAnnouncesUnknownRemainingBytes",
    "SpawnDev.WebTorrent/Torrent.cs",
    lambda s: replace_once(s,
        'Left = HasMetadata && Length > 0 ? Math.Max(0, Length - VerifiedBytes) : -1,',
        'Left = Math.Max(0, Length - VerifiedBytes),',
        "magnet left",
    ),
)
red_check(
    "Bep21_MigratedPiecesUpdateCompletionAccounting",
    "SpawnDev.WebTorrent/Torrent.Storage.cs",
    lambda s: replace_once(s,
        'SetPieceVerified(index, true);',
        'Bitfield[index] = true;',
        "migration counter bypass",
    ),
)
red_check(
    "Bep21_StreamSelectionAccountingIsIncremental",
    "SpawnDev.WebTorrent/Torrent.cs",
    lambda s: replace_once(s,
        'if (isStreamSelection)\n                AddStreamSelectionAccounting(start, end);\n            else\n                RefreshSelectedPieceAccounting();',
        'RefreshSelectedPieceAccounting();',
        "stream accounting rebuild",
    ),
)
red_check(
    "Bep21_SelectionCompletionCanFireAgain",
    "SpawnDev.WebTorrent/Torrent.cs",
    lambda s: s.replace('                Interlocked.Exchange(ref _onDoneRaised, 0);\n', ''),
)
red_check(
    "Bep21_UdpPausedAndStoppedEventsAreSentOnce",
    "SpawnDev.WebTorrent/Discovery.cs",
    lambda s: replace_once(s,
        'tasks.Add(AnnounceWithIsolation(() => t.StopAsync(), "udp"));',
        'tasks.Add(AnnounceWithIsolation(() => t.AnnounceAsync(InfoHash, _lastAdvertisedPort > 0 ? _lastAdvertisedPort : 6881, opts.Uploaded, opts.Downloaded, opts.Left, UdpTrackerClient.ParseEvent("stopped")), "udp"));',
        "duplicate UDP stop",
    ),
)
red_check(
    "Bep21_PartialSeed_AnnouncesPausedAndServesARealPeer",
    "SpawnDev.WebTorrent/Torrent.cs",
    lambda s: replace_once(s,
        'Event = StablePartialSeed ? "paused" : null,',
        'Event = null,',
        "paused tracker event",
    ),
)
