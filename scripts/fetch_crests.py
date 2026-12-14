"""离线校验队伍目录与已核验队徽。"""

import json

from generate_teams_catalog import build_catalog
from lib.crest_catalog import verified_paths
from lib.paths import CRESTS_JSON, TEAMS_JSON


def main():
    expected = build_catalog()
    images = verified_paths(expected["teams"])
    if expected != json.loads(
        TEAMS_JSON.read_text(encoding="utf-8")
    ) or images != json.loads(CRESTS_JSON.read_text(encoding="utf-8")):
        raise SystemExit(
            "队徽目录与人工登记或判例不符，请运行 python scripts/generate_teams_catalog.py"
        )
    print(f"队徽核验通过: {len(images)} / {len(expected['teams'])}")


if __name__ == "__main__":
    main()
