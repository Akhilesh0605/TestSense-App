import xml.etree.ElementTree as ET


def normalize_path(path: str):
    return path.replace("\\", "/").strip()


def parse_coverage_xml(file_path: str):
    tree = ET.parse(file_path)
    root = tree.getroot()

    coverage_data = {}

    for cls in root.findall(".//class"):
        raw_filename = cls.get("filename")
        filename = normalize_path(raw_filename)

        lines = cls.findall(".//line")

        covered_lines = []
        all_lines = []

        for line in lines:
            line_number = int(line.get("number"))
            hits = int(line.get("hits"))

            all_lines.append(line_number)

            if hits > 0:
                covered_lines.append(line_number)

        coverage_data[filename] = {
            "covered": covered_lines,
            "all": all_lines,
        }

    return coverage_data
