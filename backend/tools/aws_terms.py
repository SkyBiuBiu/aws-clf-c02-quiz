# -*- coding: utf-8 -*-
"""AWS 专有名词词表。

两类规则：
- FIX   : 直接字符串纠正（品牌前缀错配、旧译名统一、错字），无条件替换
- EXPAND: 纯中文译名 → 「中文（English）」，若后面已紧跟英文括号（或本身已在括号内）则跳过

约定（用户 2026-12-18 拍板 1A）：中文为主、首次出现附英文；产品官方英文名（Amazon S3 等）保持原样。
"""

# ---------------------------------------------------------------- FIX
FIX = [
    # 品牌前缀错配 / 大小写
    ('Amazon Snowball', 'AWS Snowball'),
    ('AWS WorkSpaces', 'Amazon WorkSpaces'),
    ('AWS Workspaces', 'Amazon WorkSpaces'),
    ('Amazon Workspaces', 'Amazon WorkSpaces'),
    ('Amazon PrivateLink', 'AWS PrivateLink'),
    ('AWS RDS', 'Amazon RDS'),
    ('AWS EC2', 'Amazon EC2'),
    # 「亚马逊 + 英文服务名」统一为官方品牌前缀 Amazon
    ('亚马逊 S3', 'Amazon S3'), ('亚马逊S3', 'Amazon S3'),
    ('亚马逊 DynamoDB', 'Amazon DynamoDB'), ('亚马逊 EC2', 'Amazon EC2'),
    ('亚马逊 RDS', 'Amazon RDS'), ('亚马逊 Lex', 'Amazon Lex'),
    ('亚马逊 GuardDuty', 'Amazon GuardDuty'), ('亚马逊 Aurora', 'Amazon Aurora'),
    ('亚马逊 Macie', 'Amazon Macie'), ('亚马逊 FSx', 'Amazon FSx'),
    ('亚马逊FSx', 'Amazon FSx'), ('亚马逊 Redshift', 'Amazon Redshift'),
    ('亚马逊 Linux', 'Amazon Linux'), ('亚马逊 EMR', 'Amazon EMR'),
    ('亚马逊 DocumentDB', 'Amazon DocumentDB'), ('亚马逊 WorkSpaces', 'Amazon WorkSpaces'),
    ('亚马逊 Kinesis', 'Amazon Kinesis'), ('亚马逊 CloudFront', 'Amazon CloudFront'),
    ('亚马逊 VPC', 'Amazon VPC'), ('亚马逊 AppStream', 'Amazon AppStream'),
    ('亚马逊 Athena', 'Amazon Athena'),
    ('亚马逊 Neptune', 'Amazon Neptune'), ('亚马逊 Alexa', 'Amazon Alexa'),
    ('亚马逊 Textract', 'Amazon Textract'), ('亚马逊 Rekognition', 'Amazon Rekognition'),
    ('亚马逊 Cognito', 'Amazon Cognito'), ('亚马逊 Lightsail', 'Amazon Lightsail'),
    ('亚马逊 EBS', 'Amazon EBS'), ('亚马逊 Route', 'Amazon Route'),
    ('亚马逊 Elastic', 'Amazon Elastic'),
    # 译名统一
    ('云采纳框架', '云采用框架'),
    ('虚拟专用云', '虚拟私有云'),
    ('客操作系统', '客户操作系统'),
    # 旧称 → 现名（2A）
    ('AWS Single Sign-On', 'AWS IAM Identity Center'),
]

# ---------------------------------------------------------------- EXPAND
EXPAND = [
    # 计算 / 容器
    ('AWS 系统管理员', 'AWS Systems Manager（系统管理器）'),
    ('AWS 代码构建', 'AWS CodeBuild（代码构建）'),
    ('AWS 代码部署', 'AWS CodeDeploy（代码部署）'),
    ('AWS 自动扩展', 'AWS Auto Scaling（自动扩展）'),
    ('AWS 云开发工具包', 'AWS 云开发工具包（AWS CDK）'),
    ('AWS 弹性灾难恢复', 'AWS Elastic Disaster Recovery（弹性灾难恢复）'),
    ('AWS 应用程序组合器', 'AWS Application Composer（应用程序组合器）'),
    ('AWS 良好构建工具', 'AWS Well-Architected Tool（良好架构工具）'),
    ('AWS 架构转换工具', 'AWS Schema Conversion Tool（AWS SCT，架构转换工具）'),
    ('AWS 本地区域', 'AWS 本地区域（AWS Local Zones）'),
    # 网络
    ('弹性负载均衡器', '弹性负载均衡（Elastic Load Balancing，ELB）'),
    ('弹性负载均衡', '弹性负载均衡（Elastic Load Balancing，ELB）'),
    ('应用程序负载均衡器', '应用程序负载均衡器（Application Load Balancer，ALB）'),
    ('网络负载均衡器', '网络负载均衡器（Network Load Balancer，NLB）'),
    ('AWS 网络防火墙', 'AWS Network Firewall（网络防火墙）'),
    # 存储
    ('磁带网关', '磁带网关（Tape Gateway）'),
    ('卷网关', '卷网关（Volume Gateway）'),
    ('AWS 存储网关', 'AWS Storage Gateway（存储网关）'),
    ('AWS 备份', 'AWS Backup（备份）'),
    # 数据库
    ('AWS 数据库迁移服务', 'AWS 数据库迁移服务（AWS DMS）'),
    # 安全 / 管理 / 计费
    ('AWS 配置', 'AWS Config（配置）'),
    ('AWS 密钥管理服务', 'AWS 密钥管理服务（AWS KMS）'),
    ('AWS 证书管理器', 'AWS 证书管理器（AWS Certificate Manager，ACM）'),
    ('AWS 安全令牌服务', 'AWS 安全令牌服务（AWS STS）'),
    ('AWS 资源访问管理器', 'AWS Resource Access Manager（AWS RAM，资源访问管理器）'),
    ('AWS 托管服务', 'AWS Managed Services（AMS，托管服务）'),
    ('AWS 市场', 'AWS Marketplace（市场）'),
    ('AWS 组织', 'AWS Organizations（组织）'),
    ('AWS 预算', 'AWS Budgets（预算）'),
    ('AWS 开发者中心', 'AWS Developer Center（开发者中心）'),
    ('AWS 支持中心', 'AWS Support Center（支持中心）'),
    ('AWS 解决方案架构师', 'AWS 解决方案架构师（Solutions Architect）'),
    ('AWS 开发人员论坛', 'AWS 开发人员论坛（AWS Developer Forums）'),
    ('AWS 合作伙伴解决方案查找器', 'AWS Partner Solution Finder（合作伙伴解决方案查找器）'),
    ('AWS 云形成', 'AWS CloudFormation（云形成）'),
    ('AWS 数据交换', 'AWS Data Exchange（数据交换）'),
    ('成本探索器', 'AWS Cost Explorer（成本探索器）'),
    ('迁移评估员', 'AWS Migration Evaluator（迁移评估器）'),
    ('自动扩展组', '自动扩展组（Auto Scaling 组）'),
    # 机器学习 / 分析（纯中文旧译名）
    ('亚马逊量子分类帐数据库', '亚马逊量子账本数据库（Amazon QLDB）'),
    ('亚马逊量子分类账数据库', '亚马逊量子账本数据库（Amazon QLDB）'),
    ('亚马逊弹性计算云', '亚马逊弹性计算云（Amazon EC2）'),
    ('亚马逊弹性容器服务', '亚马逊弹性容器服务（Amazon ECS）'),
    ('亚马逊弹性块存储', '亚马逊弹性块存储（Amazon EBS）'),
    ('亚马逊弹性文件系统', '亚马逊弹性文件系统（Amazon EFS）'),
    ('亚马逊简单存储服务', '亚马逊简单存储服务（Amazon S3）'),
    ('亚马逊简单队列服务', '亚马逊简单队列服务（Amazon SQS）'),
    ('亚马逊简单通知服务', '亚马逊简单通知服务（Amazon SNS）'),
    ('亚马逊简单电子邮件服务', '亚马逊简单电子邮件服务（Amazon SES）'),
    ('亚马逊文档数据库', '亚马逊文档数据库（Amazon DocumentDB）'),
    ('亚马逊时间流', '亚马逊时间流（Amazon Timestream）'),
    ('亚马逊海王星', '亚马逊海王星（Amazon Neptune）'),
    ('亚马逊红移', '亚马逊红移（Amazon Redshift）'),
    ('亚马逊快速洞察', '亚马逊快速洞察（Amazon QuickSight）'),
    ('亚马逊文本提取', '亚马逊文本提取（Amazon Textract）'),
    ('亚马逊莱克斯', '亚马逊莱克斯（Amazon Lex）'),
    ('亚马逊识别', '亚马逊识别（Amazon Rekognition）'),
    ('亚马逊机器映像', '亚马逊机器映像（Amazon Machine Image，AMI）'),
    ('亚马逊机器镜像', '亚马逊机器映像（Amazon Machine Image，AMI）'),
    ('亚马逊 API 网关', '亚马逊 API 网关（Amazon API Gateway）'),
    ('亚马逊 Kinesis 数据流', '亚马逊 Kinesis 数据流（Amazon Kinesis Data Streams）'),
    ('亚马逊 VPC 流日志', 'Amazon VPC 流日志（Amazon VPC Flow Logs）'),
    ('亚马逊 FSx 文件网关', 'Amazon FSx 文件网关（Amazon FSx File Gateway）'),
    ('AWS 胶', 'AWS Glue'),
]


# ---------------------------------------------------------------- REGEX_FIX
# 原数据自带的结构损坏：括号嵌套 / 重复展开
REGEX_FIX = [
    (r'AWS IAM 身份中心\s*[（(]\s*AWS IAM Identity Center（单点登录）\s*[）)]', 'AWS IAM 身份中心（AWS IAM Identity Center）'),
    (r'AWS Well-Architected Framework（AWS Well-Architected Framework（良好架构框架））', 'AWS Well-Architected Framework（良好架构框架）'),
    (r'AWS IAM Identity Center（AWS IAM Identity Center（单点登录））', 'AWS IAM Identity Center'),
    (r'IAM（AWS IAM（身份和访问管理））', 'IAM（身份和访问管理）'),
    (r'AWS IAM Identity Center\s*[（(]AWS IAM Identity Center[）)]', 'AWS IAM Identity Center'),
]


# ---------------------------------------------------------------- POLISH
# 机械润色：去掉机翻腔里最常见的第二人称与「它允许…」句式（顺序敏感，先长后短）
POLISH = [
    ('它允许您', '用户可以'),
    ('它允许用户', '用户可以'),
    ('它允许客户', '客户可以'),
    ('它允许开发人员', '开发人员可以'),
    ('它允许管理员', '管理员可以'),
    ('它允许组织', '组织可以'),
    ('它允许公司', '公司可以'),
    ('它们允许用户', '用户可以'),
    ('它们允许客户', '客户可以'),
    ('它们允许', '它们支持'),
    ('它允许', '它支持'),
    ('这允许用户', '这使用户可以'),
    ('这允许开发人员', '这使开发人员可以'),
    ('这允许电子商务公司', '这使电子商务公司可以'),
    ('这允许其他 AWS 客户', '这让其他 AWS 客户可以'),
    ('这允许全面的自带许可证（BYOL）支持', '这可以全面支持自带许可证（BYOL）'),
    ('这允许进行', '这可以进行'),
    ('这允许快速', '这可以快速'),
    ('这允许更快', '这可以更快'),
    ('这允许统一', '这可以统一'),
    ('这允许与', '这可以'),
    ('这允许', '这可以'),
    ('使您能够', '使用户能够'),
    ('帮助您', '帮助用户'),
    ('允许您', '允许用户'),
    ('您的', '用户的'),
    ('您', '用户'),
    ('你的', '用户的'),
    ('你', '用户'),
]
