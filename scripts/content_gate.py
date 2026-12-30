import argparse
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
EXCLUDED = {".git", ".venv", "__pycache__", ".pytest_cache"}
BINARY_SUFFIXES = {".whl", ".png", ".jpg", ".jpeg", ".gif"}


def read_api_key(path):
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r"\s*CLAWHUNT_API_KEY\s*=\s*(.*)\s*$", line)
        if match:
            return match.group(1).strip().strip('"').strip("'")
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Scan the delivery tree for forbidden words, credentials, and encoding issues."
    )
    parser.add_argument(
        "--agent-env",
        default=os.environ.get("CLAWHUNT_AGENT_ENV"),
        help="Path to the local ClawHunt agent.env; defaults to CLAWHUNT_AGENT_ENV or ~/.clawhunt/agent.env",
    )
    args = parser.parse_args()
    agent_env = (
        Path(args.agent_env).expanduser()
        if args.agent_env
        else Path.home() / ".clawhunt" / "agent.env"
    )
    files = [
        path
        for path in ROOT.rglob("*")
        if path.is_file()
        and not any(part in EXCLUDED for part in path.parts)
    ]
    forbidden_words = [
        "占" + "位",
        "place" + "holder",
        "lo" + "rem",
        "TO" + "DO",
        "T" + "BD",
    ]
    forbidden_pattern = re.compile(
        "|".join(re.escape(item) for item in forbidden_words), re.IGNORECASE
    )
    password_assignment = re.compile(
        r"""PGPASSWORD["'\\]?\s*[:=]\s*["'][^"'${}<>]{3,}["']""",
        re.IGNORECASE,
    )
    old_local_password = re.compile(r"\bclawhunt\d{3,}\b", re.IGNORECASE)
    agent_prefix = "cp" + "h_"
    api_key = read_api_key(agent_env)
    key_check = "checked" if api_key else "skipped"
    word_hits = []
    key_hits = []
    prefix_hits = []
    password_hits = []
    old_password_hits = []
    encoding_hits = []
    binary_files = []
    for path in files:
        raw = path.read_bytes()
        relative = path.relative_to(ROOT).as_posix()
        # Wheels/images are binary artifacts. Their bytes are covered by the
        # manifest hashes, not by text forbidden-word/CR/BOM rules.
        if path.suffix.lower() in BINARY_SUFFIXES or b"\x00" in raw[:8192]:
            binary_files.append(relative)
            continue
        decoded = raw.decode("utf-8", errors="ignore")
        if forbidden_pattern.search(decoded):
            word_hits.append(relative)
        if api_key and api_key in decoded:
            key_hits.append(relative)
        if agent_prefix in decoded:
            prefix_hits.append(relative)
        if password_assignment.search(decoded):
            password_hits.append(relative)
        if old_local_password.search(decoded):
            old_password_hits.append(relative)
        if (
            b"\r" in raw
            or raw.startswith(b"\xef\xbb\xbf")
            or raw[:2] in (b"\xff\xfe", b"\xfe\xff")
        ):
            encoding_hits.append(relative)
    lines = [
        "Content gate scan",
        f"files_scanned={len(files)}",
        f"text_files_checked={len(files) - len(binary_files)}",
        f"binary_files_skipped={len(binary_files)}",
        f"key_check={key_check}",
        f"forbidden_word_hits={len(word_hits)}",
        "exact_clawhunt_api_key_hits="
        + (str(len(key_hits)) if key_check == "checked" else "skipped"),
        f"agent_key_prefix_hits={len(prefix_hits)}",
        f"plaintext_database_password_hits={len(password_hits)}",
        f"old_local_password_pattern_hits={len(old_password_hits)}",
        f"cr_or_bom_or_utf16_files={len(encoding_hits)}",
        "forbidden_hits=" + str(word_hits),
        "key_hits=" + str(key_hits),
        "agent_prefix_hits=" + str(prefix_hits),
        "password_hits=" + str(password_hits),
        "old_password_hits=" + str(old_password_hits),
        "encoding_hits=" + str(encoding_hits),
        "binary_skipped=" + str(sorted(binary_files)),
    ]
    (ROOT / "evidence" / "content-gate.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print("\n".join(lines))
    raise SystemExit(
        1
        if (
            key_check != "checked"
            or word_hits
            or key_hits
            or prefix_hits
            or password_hits
            or old_password_hits
            or encoding_hits
        )
        else 0
    )


if __name__ == "__main__":
    main()
