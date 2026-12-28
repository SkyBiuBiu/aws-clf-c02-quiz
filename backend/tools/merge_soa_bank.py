# -*- coding: utf-8 -*-
"""合并新版 SOA-C03 246 题与已发版 219 题，跨译文去重并输出网站题库。

输入：
  - soa-c03-word-246/questions_word.json  新版 246 题（术语/解析已清洗、含题图锚点）
  - backend/banks/soa-c03.json            已发版 219 题（保留其独有题与考域标注）
  - bank-e2e/merge_matches.json           跨译文同题匹配清单（91 对，已人工审核）
输出：
  - backend/banks/soa-c03.json            合并去重后的题库（seq 1..N 连续）
  - frontend/public/bank-images/soa-c03/  8 张题图（脚本仅校验存在）

口径：以新版为主（译文与答案质量更高，含题图），旧版仅补入不重复的独有题；
      旧版内部重复题（Q98 与 Q97 同题干）一并剔除。
"""
import collections
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent        # D:/workbuddy/2026-12-18-11-31-00
REPO = HERE.parent.parent               # aws-clf-c02-quiz
NEW_SRC = ROOT / "soa-c03-word-246/questions_word.json"
OLD_SRC = ROOT / "bank-e2e/soa-c03-219.orig.json"
MATCHES = ROOT / "bank-e2e/merge_matches.json"
IMG_DIR = REPO / "frontend/public/bank-images/soa-c03"
OUT = REPO / "backend/banks/soa-c03.json"

sys.path.insert(0, str(HERE))
from build_soa_bank import classify, parse_marked_domains  # noqa: E402

# 新版 PDF 提取时的内嵌图对象 → 静态资源文件名
IMG_NAME = {
    "images_raw/img-01-obj19.jpg": "img-01.jpg",
    "images_raw/img-02-obj65.jpg": "img-02.jpg",
    "images_raw/img-03-obj98.jpg": "img-03.jpg",
    "images_raw/img-04-obj101.jpg": "img-04.jpg",
    "images_raw/img-05-obj102.jpg": "img-05.jpg",
    "images_raw/img-06-obj103.jpg": "img-06.jpg",
    "images_raw/img-07-obj106.jpg": "img-07.jpg",
    "images_raw/img-08-obj133.jpg": "img-08.jpg",
}
IMG_PREFIX = "/bank-images/soa-c03/"


def norm(t: str) -> str:
    return re.sub(r"[\s，。、；：（）()「」“”\"',.!?？：:]+", "", re.sub(r"<!--.*?-->", "", t or ""))


def main():
    new = json.loads(NEW_SRC.read_text(encoding="utf-8"))
    old = json.loads(OLD_SRC.read_text(encoding="utf-8"))
    matches = json.loads(MATCHES.read_text(encoding="utf-8"))

    dup_old = {m["old"] for m in matches}
    dup_new = {m["new"] for m in matches}
    assert len(dup_old) == len(dup_new) == len(matches), "匹配清单存在重复映射"

    # 旧版内部重复：同规范化题干只保留第一次出现的题
    old_seen, old_internal_dup = set(), []
    for q in old:
        k = norm(q["stem"])[:120]
        if k in old_seen:
            old_internal_dup.append(q["seq"])
        else:
            old_seen.add(k)
    drop_old = dup_old | set(old_internal_dup)

    # 新版 PDF 显式章节标记（若有）
    marked = {}
    md_new = ROOT / "soa-c03-word-246/source.md"
    if md_new.exists():
        marked = parse_marked_domains(md_new.read_text(encoding="utf-8"))

    out = []
    img_used = []

    # 1) 新版全量保留（seq 1..246），答案/译文以新版为准
    for item in new:
        seq = item["seq"]
        opts = [k for k in "ABCDEF" if k in item["options"]]
        assert opts == list("ABCDEF"[:len(opts)]), f"新 #{seq} 选项不连续"
        ans = "".join(sorted(set(ch for ch in item["answer"].upper() if ch in opts)))
        assert ans and all(c in opts for c in ans), f"新 #{seq} 答案非法"
        stem = item["stem"].strip()
        options = []
        images = {}
        for k in opts:
            text = item["options"][k].strip()
            if not text:
                # 纯图片选项（Q180）：留占位文本以通过结构校验，前端有图时不展示
                text = "（见下图）"
            options.append([k, text])
        si = item.get("stem_img")
        if si:
            fn = IMG_NAME[si["src"]]
            assert (IMG_DIR / fn).exists(), fn
            images["stem"] = {"src": IMG_PREFIX + fn, "after": si["after"], "width": si["width"]}
            img_used.append(fn)
        oi = item.get("option_imgs", {})
        if oi:
            images["options"] = {}
            for k, v in oi.items():
                fn = IMG_NAME[v["src"]]
                assert (IMG_DIR / fn).exists(), fn
                images["options"][k] = {"src": IMG_PREFIX + fn, "width": v["width"]}
                img_used.append(fn)
        dom, _ = classify({"seq": seq, "stem": stem, "options": item["options"], "explain": item["explain"]}, marked)
        q = {
            "seq": len(out) + 1, "orig": seq, "domain": dom,
            "stem": stem, "options": options, "answer": ans,
            "explain": item["explain"].strip(),
        }
        if images:
            q["images"] = images
        out.append(q)

    # 2) 旧版独有题按原顺序追加
    added = []
    for item in old:
        if item["seq"] in drop_old:
            continue
        q = {
            "seq": len(out) + 1, "orig": item["orig"], "domain": item["domain"],
            "stem": item["stem"].strip(), "options": item["options"],
            "answer": item["answer"], "explain": item["explain"].strip(),
        }
        out.append(q)
        added.append(item["seq"])

    # 3) 全量质检：seq 连续、题干唯一、答案合法
    assert [q["seq"] for q in out] == list(range(1, len(out) + 1))
    seen = {}
    for q in out:
        k = norm(q["stem"])[:120]
        assert k not in seen, f"残留重复: #{seen[k]} 与 #{q['seq']}"
        seen[k] = q["seq"]
        letters = [L for L, _ in q["options"]]
        assert letters == list("ABCDEF"[:len(letters)]), f"#{q['seq']} 选项不连续"
        assert all(t.strip() for _, t in q["options"]), f"#{q['seq']} 空选项"
        assert q["answer"] and all(c in letters for c in q["answer"]), f"#{q['seq']} 答案非法"

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    dist = collections.Counter(q["domain"] for q in out)
    print("输出:", OUT)
    print(f"题数: {len(new)} 新版 + {len(old) - len(drop_old)} 旧版独有 = {len(out)}")
    print(f"去重: 跨版同题 {len(dup_old)} + 旧版内部重复 {len(old_internal_dup)} (旧Q{old_internal_dup})")
    print(f"旧版追加题号: {added}")
    print("考域分布:", {d: dist.get(d, 0) for d in ("S1", "S2", "S3", "S4", "S5")})
    print("题图:", len(img_used), "张 /", len(set(img_used)), "个文件, 涉及题号:",
          [q["seq"] for q in out if "images" in q])
    print("空解析:", [q["seq"] for q in out if not q["explain"]])
    print("多选:", sum(1 for q in out if len(q["answer"]) > 1),
          "选项数:", dict(sorted(collections.Counter(len(q["options"]) for q in out).items())))


if __name__ == "__main__":
    main()
