def parse_diff(diff_text: str):
    changed_files = {}

    current_file = None
    current_line = 0
    inside_hunk = False
    old_file = None

    for line in diff_text.split("\n"):
        if line.startswith("diff --git"):
            current_file = None
            inside_hunk = False
            old_file = None

        elif line.startswith("--- a/"):
            old_file = line.replace("--- a/", "").strip()

        elif line.startswith("+++ b/"):
            new_file = line.replace("+++ b/", "").strip()

            changed_files[new_file] = {
                "lines": [],
                "old_file": old_file,
            }

            current_file = new_file

        elif line.startswith("@@"):
            inside_hunk = True

            parts = line.split(" ")
            new_file_part = parts[2]
            start_line = int(new_file_part.split(",")[0].replace("+", ""))
            current_line = start_line

        elif inside_hunk and current_file:
            if line.startswith("+") and not line.startswith("+++"):
                changed_files[current_file]["lines"].append(current_line)
                current_line += 1

            elif line.startswith("-"):
                continue

            else:
                current_line += 1

    changed_files = {
        file: data
        for file, data in changed_files.items()
        if data["lines"]
    }

    return changed_files
