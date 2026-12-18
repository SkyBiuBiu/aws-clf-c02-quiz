# -*- coding: utf-8 -*-
"""给题库按 AWS CLF-C02 四大考域打标签（关键词加权规则，可复现）。

四大域名（官方占比）：
  D1 Cloud Concepts           云概念 (24%)
  D2 Security & Compliance    安全与合规 (30%)
  D3 Cloud Technology & Services 云技术与服务 (29%)
  D4 Billing, Pricing & Support  计费、定价与支持 (17%)

策略：对每题的 stem + options + explain 计算各域关键词命中分，取最高分为主域。
无法判别时归入 D3（技术与服务覆盖最广）。
用法: python tag_domains.py
"""
import json, re
from pathlib import Path

BASE = Path(__file__).resolve().parent
QFILE = BASE / "questions.json"

DOMAINS = {
    "D1": {
        "name": "云概念 Cloud Concepts",
        "kw": [
            "云优势","云的价值","云治理","云采用","迁移到云","上云","数字化转型","业务影响",
            "six advantages","六项优势","资本支出","capex","opex","运营支出","弹性","可扩展性",
            "高可用性","敏捷","创新","规模经济","全球覆盖","虚拟化","云原生","职责分离",
            "AWS 云","云计算机","云架构","云战略","迁移策略","6R","重新托管","重构","云经济",
            "优势","好处","受益","带来","特征","特点","概念","定义","模型","框架",
            "云采用框架","aws caf","业务收益","经济效益","推动创新","业务敏捷","高可靠",
            "哪种观点","哪种说法","以下哪个优势","主要优势","关键优势","价值主张",
        ],
    },
    "D2": {
        "name": "安全与合规 Security & Compliance",
        "kw": [
            "iam","身份和访问管理","用户","组","角色","策略","权限","mfa","多因素","认证","授权",
            "加密","kms","密钥","静态加密","传输中加密","ssl","tls","合规性","审计","audit",
            "共享责任模型","责任共担","安全","security","防火墙","安全组","网络 acl","waf",
            "shield","guardduty","inspector","config","cloudtrail","cloudwatch logs","detective",
            "macie","secrets manager","hsm","云hsm","access analyzer","artifact","艺术ifact",
            "最低权限","最小权限","root 用户","root用户","账户根用户","billing permission",
            "安全凭证","访问密钥","临时凭证","sts","sso","单点登录","identity center","目录服务",
        ],
    },
    "D3": {
        "name": "云技术与服务 Cloud Technology & Services",
        "kw": [
            "ec2","s3","ebs","efs","fsx","rds","dynamodb","aurora","redshift","neptune","documentdb",
            "lambda","ecs","eks","fargate","容器","docker","kubernetes","批处理","batch",
            "vpc","子网","路由表","internet gateway","nat","弹性 ip","elb","负载均衡","cloudfront",
            "route 53","route53","dns","direct connect","vpn"," Transit gateway","transit gateway",
            "sqs","sns","eventbridge","step functions","api gateway","kinesis","mq",
            "cloudwatch","cloudformation","systems manager","系统管理器","弹性 beanstalk","elastic beanstalk",
            "自动伸缩","auto scaling","ami","快照","备份","backup","存储桶","bucket","存储类别",
            "glacier","标准存储","生命周期","版本控制","复制","加密卷","实例类型","按需实例",
            "预留实例","spot","竞价","专用主机","ami","可用区","区域","edge location","边缘站点",
            "全球加速","弹性网络接口","eni","网络接口","aws 全球基础设施","充分","high performance computing",
        ],
    },
    "D4": {
        "name": "计费、定价与支持 Billing, Pricing & Support",
        "kw": [
            "定价","价格","成本","费用","计费","账单","billing","cost explorer","成本探索器",
            "budget","预算","预算管理","cost and usage report","cur","成本和使用情况报告",
            "节省计划","savings plans","预留实例","ri","spot 实例","免费套餐","free tier",
            "aws 定价计算器","pricing calculator","总成本","tco","付款","发票","消费税","税费",
            "support","支持计划","support plan","basic support","developer support","business support",
            "enterprise support","aws 支持","技术支持","客户支持","案例","case","工单",
            "trusted advisor","健康检查","personal health dashboard","服务健康仪表板","status page",
            "服务等级协议","sla","服务限制","限额","配额","quota","aws 组织","organizations",
            "合并账单","consolidated billing","成本分配标签","成本标签","成本优化","优化成本",
            "aws marketplace","市场","计费指挥家","billing conductor","费用 Explorer",
        ],
    },
}

# 预处理：小写、占位
COMPILED = {
    d: [re.escape(k.lower()) for k in v["kw"]] for d, v in DOMAINS.items()
}


def classify(q):
    text = (q.get("stem", "") + " " +
            " ".join(t for _, t in q.get("options", [])) + " " +
            q.get("explain", "")).lower()
    scores = {}
    for d, kws in COMPILED.items():
        s = 0
        for k in kws:
            s += text.count(k)
        scores[d] = s
    # 取最高分；全 0 或并列时按优先级 D2>D3>D4>D1 打破（更贴合考试分布）
    top = max(scores.values())
    if top == 0:
        return "D3", scores
    order = ["D2", "D3", "D4", "D1"]
    winners = [d for d in order if scores[d] == top]
    return winners[0], scores


def main():
    qs = json.loads(QFILE.read_text(encoding="utf-8"))
    dist = {}
    for q in qs:
        d, _ = classify(q)
        q["domain"] = d
        dist[d] = dist.get(d, 0) + 1
    QFILE.write_text(json.dumps(qs, ensure_ascii=False, indent=2), encoding="utf-8")
    print("打标完成，分布：")
    for d in ["D1", "D2", "D3", "D4"]:
        print(f"  {d} {DOMAINS[d]['name']}: {dist.get(d, 0)}")
    print("总题数:", len(qs))


if __name__ == "__main__":
    main()
