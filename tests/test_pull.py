"""polysim-pull against a fake server (a directory and a fake ssh/scp)."""

import hashlib
import shlex
import shutil

from polysim.pull import Puller


class FakeServer:
    def __init__(self, root, writing=()):
        self.root = root  # stands for ~ on the server
        self.writing = set(writing)  # files still being written
        self.corrupt_next_scp = False
        self.calls = []

    def run(self, args):
        self.calls.append(args)
        if args[0] == "scp":
            src, dst = args[-2], args[-1]
            rel = src.split(":", 1)[1]
            shutil.copyfile(self.root / rel, dst)
            if self.corrupt_next_scp:
                self.corrupt_next_scp = False
                with open(dst, "r+b") as f:
                    f.write(b"X")
            return ""
        cmd = args[-1]
        if cmd.startswith("sha256sum "):
            p = self.root / shlex.split(cmd)[1]
            return hashlib.sha256(p.read_bytes()).hexdigest() + "  " + str(p) + "\n"
        if cmd.startswith("touch "):
            (self.root / shlex.split(cmd)[1]).touch()
            return ""
        assert cmd.startswith("cd ") and "find" in cmd
        base = self.root / shlex.split(cmd)[1]
        out = []
        for kind in ("raw", "prices"):
            for p in sorted((base / kind).glob("*.jsonl.gz")):
                rel = f"{kind}/{p.name}"
                if rel not in self.writing:
                    out.append(f"F {rel} {p.stat().st_size}")
            for p in sorted((base / kind).glob("*.jsonl.gz.copied")):
                out.append(f"C {kind}/{p.name}")
        return "\n".join(out) + "\n"


def make_server(tmp_path):
    root = tmp_path / "server"
    data = root / "polymarket-terminal" / "data"
    (data / "raw").mkdir(parents=True)
    (data / "prices").mkdir(parents=True)
    (data / "raw" / "market-20261214-20.jsonl.gz").write_bytes(b"hour 20" * 100)
    (data / "raw" / "market-20261214-21.jsonl.gz").write_bytes(b"hour 21, still writing")
    (data / "prices" / "prices-20261214-20.jsonl.gz").write_bytes(b"prices 20")
    return root, data


def test_pull_copies_finished_hours_checks_them_and_marks_them_on_the_server(tmp_path):
    root, data = make_server(tmp_path)
    srv = FakeServer(root, writing={"raw/market-20261214-21.jsonl.gz"})
    local = tmp_path / "home" / "data"
    p = Puller("vps", local_dir=local, identity="/k/polysim_vps", run=srv.run)
    st = p.pull_once()
    assert st["copied"] == 2 and st["marked"] == 2 and st["failed"] == 0
    assert (local / "raw" / "market-20261214-20.jsonl.gz").read_bytes() == b"hour 20" * 100
    assert (local / "prices" / "prices-20261214-20.jsonl.gz").read_bytes() == b"prices 20"
    assert not (local / "raw" / "market-20261214-21.jsonl.gz").exists()  # still being written
    assert (data / "raw" / "market-20261214-20.jsonl.gz.copied").exists()
    assert not (data / "raw" / "market-20261214-21.jsonl.gz.copied").exists()
    assert all("BatchMode=yes" in c and "/k/polysim_vps" in c for c in srv.calls)
    # a second run has nothing to do
    assert p.pull_once() == {"copied": 0, "marked": 0, "skipped": 2, "failed": 0, "bytes": 0}


def test_a_corrupted_copy_is_not_marked_and_is_retried(tmp_path):
    root, data = make_server(tmp_path)
    srv = FakeServer(root, writing={"raw/market-20261214-21.jsonl.gz", "prices/prices-20261214-20.jsonl.gz"})
    srv.corrupt_next_scp = True
    local = tmp_path / "home" / "data"
    p = Puller("vps", local_dir=local, run=srv.run)
    st = p.pull_once()
    assert st["failed"] == 1 and st["marked"] == 0
    assert not (data / "raw" / "market-20261214-20.jsonl.gz.copied").exists()
    assert not (local / "raw" / "market-20261214-20.jsonl.gz").exists()
    st = p.pull_once()
    assert st["copied"] == 1 and (data / "raw" / "market-20261214-20.jsonl.gz.copied").exists()
