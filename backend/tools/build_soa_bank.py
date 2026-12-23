# -*- coding: utf-8 -*-
"""把整理好的 SOA-C03 中文题库转成网站题库格式：backend/banks/soa-c03.json

输入：soa-c03-word/questions_final.json（219 题，术语与解析已清洗）
输出：backend/banks/soa-c03.json（与主题库 questions.json 同结构）
考域：按 AWS Certified CloudOps Engineer - Associate (SOA-C03) 官方 5 大内容领域 S1-S5；
      原 PDF 中带章节标记的题直接采用原标记，其余按关键词加权归类。
"""
import collections
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
BANK_DIR = HERE.parent / "banks"
SRC = Path(r"D:\workbuddy\2026-12-18-11-31-00\soa-c03-word\questions_final.json")
SRC_MD = Path(r"D:\workbuddy\2026-12-18-11-31-00\soa-c03-word\source.md")
OUT = BANK_DIR / "soa-c03.json"

DOMAIN_NAMES = {
    "S1": "监控、日志记录、分析、修复和性能优化",
    "S2": "可靠性和业务连续性",
    "S3": "部署、预置和自动化",
    "S4": "安全性与合规性",
    "S5": "联网和内容分发",
}
MARK_MAP = {
    "监控、日志记录、分析、修复和性能优化": "S1",
    "监控、日志记录、分析、修复": "S1",
    "性能优化": "S1",
    "可靠性与业务连续性": "S2",
    "部署、供应和自动化": "S3",
    "部署、预置和自动化": "S3",
    "安全与合规": "S4",
    "安全性与合规性": "S4",
    "网络与内容分发": "S5",
    "联网和内容分发": "S5",
}

# 关键词按「领域 -> (高权重词, 普通词)」组织；命中按词长计分，避免短词误判
KW = {
    "S1": (
        ["CloudWatch", "警报", "指标筛选", "指标过滤器", "指标", "日志", "SLO", "SLI",
         "Trusted Advisor", "Health Dashboard", "X-Ray", "Prometheus", "性能", "吞吐量",
         "瓶颈", "延迟过高", "故障排除", "排查", "根因", "诊断", "告警", "阈值", "仪表板",
         "ConsumedReadCapacityUnits", "节流", "受到限制", "指标组"],
        ["监控", "观察", "分析", "报告", "统计", "可用性", "通知", "事件", "优化", "缓慢"],
    ),
    "S2": (
        ["备份", "还原", "恢复", "灾难恢复", "业务连续性", "高可用", "多可用区", "容错",
         "故障转移", "RTO", "RPO", "Auto Scaling", "自动扩展", "自动缩放", "弹性", "扩展组",
         "只读副本", "跨区域", "快照", "冗余", "韧性", "容量", "横向扩展", "垂直扩展"],
        ["可用区", "副本", "重启", "停机", "中断", "冗余", "扩容", "缩容", "可靠性"],
    ),
    "S3": (
        ["CloudFormation", "AWS CDK", "模板", "堆栈", "预置", "置备", "部署", "自动化",
         "Systems Manager", "Patch Manager", "State Manager", "Session Manager", "CodeDeploy",
         "CodePipeline", "CodeBuild", "Image Builder", "用户数据", "基线", "自动创建",
         "自动安装", "自动更新", "自动执行", "按序", "参数存储", "Parameter Store"],
        ["编排", "脚本", "例行", "实例初始化", "配置管理", "版本", "发布", "流水线"],
    ),
    "S4": (
        ["IAM", "策略", "角色", "权限", "安全组", "网络 ACL", "NACL", "KMS", "加密",
         "密钥", "Secrets Manager", "合规", "AWS Config", "GuardDuty", "Security Hub",
         "Inspector", "Macie", "WAF", "Shield", "根用户", "MFA", "组织", "SCP",
         "Control Tower", "Artifact", "凭证", "访问密钥", "证书", "TLS", "审计", "未授权",
         "安全要求", "安全审核", "防护", "规则"],
        ["安全", "身份", "认证", "授权", "敏感", "保护", "禁止", "阻止", "限制访问"],
    ),
    "S5": (
        ["VPC", "子网", "路由表", "NAT 网关", "互联网网关", "Transit Gateway",
         "Direct Connect", "VPN", "Route 53", "DNS", "CloudFront", "CDN", "内容分发",
         "应用负载均衡", "网络负载均衡", "负载均衡", "目标组", "PrivateLink", "终端节点",
         "端点", "CIDR", "IP 地址", "弹性 IP", "缓存", "边缘", "入站流量", "出站流量",
         "网络连接", "流量路由", "加权随机", "粘性会话", "ALB", "NLB", "ELB"],
        ["网络", "路由", "域名", "连接", "带宽", "延迟", "分发", "代理"],
    ),
}


def parse_marked_domains(md_text: str) -> dict:
    """从原始 markdown 中抽取题号前显式给出的章节标记。"""
    s = re.sub(r"<!-- Page \d+ -->", "", md_text)
    s = re.sub(r"^###\s*", "", s, flags=re.M)
    ans = [m.start() for m in re.finditer(r"答案\s*[:：]", s)]
    marked = {}
    prev = 0
    for i, a in enumerate(ans, 1):
        seg = s[prev:a]
        m = list(re.finditer(r"(?<!\d)" + str(i) + r"\.(?!\d)", seg))
        if m:
            body = seg[m[0].end():]
            # 标记出现在题干开头（可能带 \[ 或 中文括号残留）
            head = body[:140]
            mm = re.search(r"\\*\[([^\]]{2,40})\]", head)
            if mm:
                label = mm.group(1).strip().rstrip("\\").strip()
                if label in MARK_MAP:
                    marked[i] = MARK_MAP[label]
        prev = a
    return marked


def classify(item: dict, marked: dict) -> tuple:
    seq = item["seq"]
    if seq in marked:
        return marked[seq], "pdf-mark"
    text = item["stem"] + " " + " ".join(item["options"].values())
    aux = item["explain"]
    scores = {}
    for d, (strong, weak) in KW.items():
        sc = 0.0
        for w in strong:
            c = text.count(w)
            if c:
                sc += (3.0 + len(w) * 0.15) * min(c, 3)
            sc += aux.count(w) * 0.5
        for w in weak:
            c = text.count(w)
            if c:
                sc += (1.0 + len(w) * 0.1) * min(c, 3)
            sc += aux.count(w) * 0.2
        scores[d] = sc
    best = max(scores, key=lambda k: scores[k])
    return best, "keyword"


def main():
    src = json.loads(SRC.read_text(encoding="utf-8"))
    marked = parse_marked_domains(SRC_MD.read_text(encoding="utf-8")) if SRC_MD.exists() else {}
    out = []
    methods = collections.Counter()
    for item in src:
        seq = item["seq"]
        dom, how = classify(item, marked)
        methods[how] += 1
        opts = [k for k in "ABCDEF" if k in item["options"]]
        assert opts == list("ABCDEF"[:len(opts)]), f"#{seq} 选项不连续: {opts}"
        ans = "".join(sorted(set(ch for ch in item["answer"].upper() if ch in "ABCDEF")))
        assert ans and all(c in opts for c in ans), f"#{seq} 答案非法: {ans}"
        out.append({
            "seq": seq,
            "orig": seq,
            "domain": dom,
            "stem": item["stem"].strip(),
            "options": [[k, item["options"][k].strip()] for k in opts],
            "answer": ans,
            "explain": item["explain"].strip(),
        })
    BANK_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    dist = collections.Counter(q["domain"] for q in out)
    print("生成:", OUT, "题数:", len(out))
    print("归类来源:", dict(methods), "PDF 显式标记题号:", sorted(marked))
    print("考域分布:", {d: dist.get(d, 0) for d in DOMAIN_NAMES})
    print("选项数:", dict(collections.Counter(len(q["options"]) for q in out)))
    print("多选:", sum(1 for q in out if len(q["answer"]) > 1), "空解析:", [q["seq"] for q in out if not q["explain"]])


if __name__ == "__main__":
    main()
