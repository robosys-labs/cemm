"""Apply final-fixes patches with tolerance for context mismatches.

For each hunk that fails context matching, report it and skip.
Apply all successful hunks in-place.
"""
import sys
from pathlib import Path
from dataclasses import dataclass

BASELINE = "3ebdb26f6b9247bbf73583e7fd3aac12c054679a"
PATCH_GLOB = "[0-9][0-9][0-9][0-9]-*.patch"

@dataclass
class Hunk:
    lines: list[str]

@dataclass
class FilePatch:
    path: str
    new_file: bool
    hunks: list[Hunk]

def parse_fragment(text):
    lines = text.splitlines(keepends=True)
    result = []
    current = None
    current_hunk = None
    for line in lines:
        if line.startswith("diff --git "):
            if current is not None:
                if current_hunk is not None:
                    current.hunks.append(current_hunk)
                result.append(current)
            parts = line.rstrip("\n").split()
            b_path = parts[3]
            current = FilePatch(b_path[2:], False, [])
            current_hunk = None
            continue
        if current is None:
            continue
        if line.startswith("new file mode "):
            current.new_file = True
            continue
        if line.startswith("@@"):
            if current_hunk is not None:
                current.hunks.append(current_hunk)
            current_hunk = Hunk([])
            continue
        if line.startswith(("--- ", "+++ ", "index ", "old mode ", "new mode ")):
            continue
        if current_hunk is None:
            continue
        if line.startswith("\\ No newline"):
            continue
        if line in {"\n", "\r\n"}:
            current_hunk.lines.append(("+" if current.new_file else " ") + line)
            continue
        if not line or line[0] not in " +-":
            continue
        if current.new_file and line.startswith(" "):
            line = "+" + line[1:]
        current_hunk.lines.append(line)
    if current is not None:
        if current_hunk is not None:
            current.hunks.append(current_hunk)
        result.append(current)
    return result

def old_new(hunk):
    old, new = [], []
    for line in hunk.lines:
        prefix, body = line[0], line[1:]
        if prefix in " -":
            old.append(body)
        if prefix in " +":
            new.append(body)
    return old, new

def all_matches(haystack, needle):
    if not needle:
        return [len(haystack)]
    end = len(haystack) - len(needle) + 1
    return [i for i in range(max(0, end)) if haystack[i:i+len(needle)] == needle]

def main():
    repo = Path(".")
    bundle = Path(r"C:\Users\Son\Downloads\cemm-v350-final-fixes")
    fragments = sorted(bundle.glob(PATCH_GLOB))
    
    parsed = []
    for fragment in fragments:
        parsed.extend(parse_fragment(fragment.read_text(encoding="utf-8")))
    
    # Group by file path
    by_path = {}
    for patch in parsed:
        if patch.path not in by_path:
            by_path[patch.path] = []
        by_path[patch.path].append(patch)
    
    failed_hunks = []
    applied_count = 0
    
    for rel, patches in sorted(by_path.items()):
        path = repo / rel
        if patches[0].new_file:
            # New file - just write content
            all_lines = []
            for patch in patches:
                for hunk in patch.hunks:
                    _, new = old_new(hunk)
                    all_lines.extend(new)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(all_lines), encoding="utf-8")
            applied_count += 1
            print(f"  NEW: {rel}")
            continue
        
        if not path.exists():
            failed_hunks.append((rel, 0, "file does not exist"))
            continue
        
        current = path.read_text(encoding="utf-8").splitlines(keepends=True)
        cursor = 0
        
        for patch in patches:
            for num, hunk in enumerate(patch.hunks, 1):
                old, new = old_new(hunk)
                matches = all_matches(current, old)
                eligible = [i for i in matches if i >= cursor]
                
                if len(eligible) >= 1:
                    index = eligible[0]
                    current[index:index+len(old)] = new
                    cursor = index + len(new)
                elif len(matches) == 1:
                    index = matches[0]
                    current[index:index+len(old)] = new
                    cursor = index + len(new)
                else:
                    failed_hunks.append((rel, num, f"no match; old={old[:3]}"))
                    print(f"  SKIP: {rel} hunk {num} - context mismatch")
        
        path.write_text("".join(current), encoding="utf-8")
        applied_count += 1
        print(f"  OK: {rel}")
    
    print(f"\nApplied to {applied_count} files, {len(failed_hunks)} hunks skipped")
    if failed_hunks:
        print("\nFailed hunks (need manual application):")
        for rel, num, reason in failed_hunks:
            print(f"  {rel} hunk {num}: {reason}")
    
    return 0 if not failed_hunks else 1

if __name__ == "__main__":
    raise SystemExit(main())
