# -*- coding: utf-8 -*-
"""术语校订表：把题库题干/选项/解析中的机翻或非官方 AWS 中文表述统一为官方中文术语。

在 fix_questions.py 的风格重写之后作为最后一步执行（幂等）。
每条为 (错误写法, 官方/规范写法)，按顺序替换，长串在前避免二次命中。
依据：AWS 中国区文档（docs.amazonaws.cn）常用译法。
"""
REPLACEMENTS = [
    # IAM：assume a role 官方译作「代入角色」（或「担任角色」），不是「假定角色」
    ("假定角色", "代入角色"),
    # 访问密钥术语：访问密钥 ID + 秘密访问密钥（AWS 中文文档用语）
    ("在应用程序中直接硬编码 IAM 用户的密钥和访问密钥，并上传文件。",
     "在应用程序中直接硬编码 IAM 用户的访问密钥 ID 和秘密访问密钥，并上传文件。"),
    ("在 EC2 实例上将 IAM 用户的密钥和访问密钥存储在文本文件中，读取密钥，然后上传文件。",
     "在 EC2 实例上将 IAM 用户的访问密钥 ID 和秘密访问密钥存储在文本文件中，读取密钥，然后上传文件。"),
    ("在 Amazon EC2 上使用访问密钥和秘密访问密钥。",
     "在 Amazon EC2 上使用访问密钥 ID 和秘密访问密钥。"),
    # hypervisor：虚拟机管理程序 / 虚拟化管理程序
    ("安装并修补机器虚拟机。", "安装并修补虚拟化管理程序。"),
    # AMS landing zone：着陆区（官方文档用「着陆区」，不是「登录区域」）
    ("登录区域和网络管理", "着陆区与网络管理"),
    # AWS Application Composer：官方未译作「应用程序组合器」
    ("AWS Application Composer（应用程序组合器）", "AWS Application Composer（无服务器应用可视化设计工具）"),
    # CloudFormation：不译作「云形成」
    ("AWS CloudFormation（云形成）", "AWS CloudFormation"),
    # EC2 Image Builder / AMI：image 在 EC2/AMI 语境下为「映像」，容器场景才是「镜像」
    ("EC2 图像构建器", "Amazon EC2 Image Builder（EC2 映像构建器）"),
    ("EC2 镜像构建器", "Amazon EC2 Image Builder（EC2 映像构建器）"),
    ("亚马逊机器镜像（AMI）", "亚马逊机器映像（AMI）"),
    ("Amazon EC2 镜像", "Amazon EC2 映像"),
    ("AMI 是镜像本身", "AMI 是映像本身"),
    ("服务器镜像", "服务器映像"),
    ("预装防火墙的镜像", "预装防火墙的映像"),
    ("EC2 Image Builder 用于构建镜像", "EC2 Image Builder 用于构建映像"),
    # Spot：官方为「竞价型实例」「竞价型实例集」（Spot Fleet）
    ("Spot Fleet（竞价实例舰队）", "Spot Fleet（竞价型实例集）"),
    ("竞价实例", "竞价型实例"),
    # CloudFront：edge location 官方译作「边缘站点」
    ("边缘位置", "边缘站点"),
    # Availability Zone：官方译作「可用区」
    ("可用区域", "可用区"),
    # policy：AWS 语境下为「策略」，不是「政策」
    ("生命周期政策", "生命周期策略"),
    ("存储桶政策", "存储桶策略"),
    ("数据保护政策", "数据保护策略"),
    ("帐户", "账户"),
    # identity provider：官方文档常用「身份提供商」
    ("身份提供者 （IdP）", "身份提供商（IdP）"),
    ("身份提供者", "身份提供商"),
    # Technical Account Manager (TAM)：技术客户经理
    ("技术支持账户经理", "技术客户经理"),
    ("技术账户经理", "技术客户经理"),
    ("AWS 账户经理", "AWS 客户经理"),
    # guest OS：官方文档常用「客户操作系统」
    ("来宾操作系统", "客户操作系统"),
    # placement group：官方译作「置放群组」
    ("放置组", "置放群组"),
    # right-sizing：合理调整规模
    ("合适尺寸", "合理调整规模"),
    ("正确尺寸", "合理调整规模"),
    ("正确规模", "合理调整规模"),
    ("合理调整规模机会", "合理调整规模的机会"),
    # Service Quotas：旧称「服务限制」现统一为「服务配额」
    ("服务限制", "服务配额"),
    # colocation：主机托管环境
    ("共址环境", "主机托管环境"),
    # Shared Responsibility Model：官方译作「责任共担模型」
    ("共享责任", "责任共担"),
    # Well-Architected 支柱：官方中文为「卓越运营」
    ("运营卓越", "卓越运营"),
    # 英文粘连笔误
    ("AWSShared", "AWS Shared"),
    ("AmazonEBS", "Amazon EBS"),
    # 零散术语统一
    ("VPC 终端节点", "VPC 端点"),
    ("资源标记", "资源标签"),
    ("在 AWS 资源中实施强制标记", "在 AWS 资源中强制实施标签"),
    # 量词：AWS 服务/工具称「个」不称「家」（机翻 Which AWS service → 哪家 AWS 服务）
    ("哪家 AWS ", "哪个 AWS "),
    # Virtual Private Gateway：虚拟私有网关（与题库其余处及 AWS 中文文档一致）
    ("虚拟专用网关", "虚拟私有网关"),
    # Elastic Network Interface：弹性网络接口
    ("弹性网卡", "弹性网络接口"),
    # CloudFront：统一用「边缘站点」
    ("CloudFront 位置与边缘站点用于缓存内容", "CloudFront 边缘站点用于缓存内容"),
    ("在多个 Amazon CloudFront 位置使用 EC2 实例。", "在多个 Amazon CloudFront 边缘站点使用 EC2 实例。"),
    # 语病收尾（原句为机翻残句）
    ("使用标签为资源标签业务部门、环境和应用程序", "使用标签为资源添加业务部门、环境和应用程序等标记"),
    ("免费提供 Amazon EC2 资源的合理调整规模建议", "免费提供关于 Amazon EC2 资源的合理调整规模建议"),
    # 服务名中英混排：Amazon ECS 官方中文名
    ("Amazon Elastic 容器服务（Amazon ECS）", "亚马逊弹性容器服务（Amazon ECS）"),
]


def apply_term_fixes(text):
    if not text:
        return text
    for old, new in REPLACEMENTS:
        if old in text:
            text = text.replace(old, new)
    return text
