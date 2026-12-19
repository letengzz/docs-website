// 酒店房态与预订管理
export const HotelPMS = [
  {
    text: "酒店房态与预订管理工程",
    link: "/docs/Backend/HotelPMS/index.md",
    items: [
      { text: "总览：七段链与三个「还剩几间房」", link: "/docs/Backend/HotelPMS/Overview/index.md" },
      { text: "预订：保留时限、担保与渠道单号", link: "/docs/Backend/HotelPMS/Booking/index.md" },
      { text: "房量与房态：为什么房态不能是一个字段", link: "/docs/Backend/HotelPMS/RoomInventory/index.md" },
      { text: "价格日历：四维价格、派生顺序与锁价", link: "/docs/Backend/HotelPMS/RateCalendar/index.md" },
      { text: "入住与在住：从房型到房号", link: "/docs/Backend/HotelPMS/CheckIn/index.md" },
      { text: "夜审与间夜：营业日不等于自然日", link: "/docs/Backend/HotelPMS/NightAudit/index.md" },
      { text: "渠道与对账：三个金额与四种差额", link: "/docs/Backend/HotelPMS/ChannelRecon/index.md" },
      { text: "实战：九表四约束十六条断言", link: "/docs/Backend/HotelPMS/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/HotelPMS/FAQ/index.md" },
    ],
  },
];
// 医保结算与 DRG 付费
export const MedicalSettlement = [
  {
    text: "医保结算与 DRG 付费工程",
    link: "/docs/Backend/MedicalSettlement/index.md",
    items: [
      { text: "总览：三个「这一例花了多少」", link: "/docs/Backend/MedicalSettlement/Overview/index.md" },
      { text: "费用明细与医嘱计费", link: "/docs/Backend/MedicalSettlement/FeeDetail/index.md" },
      { text: "目录三分类与先行自付", link: "/docs/Backend/MedicalSettlement/Catalog/index.md" },
      { text: "起付线、封顶线与年度累计", link: "/docs/Backend/MedicalSettlement/Deductible/index.md" },
      { text: "病案首页与 DRG 入组", link: "/docs/Backend/MedicalSettlement/Grouping/index.md" },
      { text: "结算清单与基金支付", link: "/docs/Backend/MedicalSettlement/Settlement/index.md" },
      { text: "高低倍率与结余留用", link: "/docs/Backend/MedicalSettlement/Outlier/index.md" },
      { text: "对账、跨月归属与冲红", link: "/docs/Backend/MedicalSettlement/Reconciliation/index.md" },
      { text: "实战：九表三触发器十三断言", link: "/docs/Backend/MedicalSettlement/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MedicalSettlement/FAQ/index.md" },
    ],
  },
];
// 仓储作业与波次拣选
export const WarehouseOps = [
  {
    text: "仓储作业与波次拣选工程",
    link: "/docs/Backend/WarehouseOps/index.md",
    items: [
      { text: "总览：七段库内作业链", link: "/docs/Backend/WarehouseOps/Overview/index.md" },
      { text: "库位模型与容量", link: "/docs/Backend/WarehouseOps/LocationModel/index.md" },
      { text: "收货与上架策略", link: "/docs/Backend/WarehouseOps/InboundPutaway/index.md" },
      { text: "库存快照与批次", link: "/docs/Backend/WarehouseOps/StockSnapshot/index.md" },
      { text: "波次与拣选路径", link: "/docs/Backend/WarehouseOps/WavePicking/index.md" },
      { text: "复核、打包与交接", link: "/docs/Backend/WarehouseOps/Packing/index.md" },
      { text: "循环盘点与差异处理", link: "/docs/Backend/WarehouseOps/CycleCount/index.md" },
      { text: "作业度量与产能", link: "/docs/Backend/WarehouseOps/Metrics/index.md" },
      { text: "实战：从库位到交接的可运行闭环", link: "/docs/Backend/WarehouseOps/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/WarehouseOps/FAQ/index.md" },
    ],
  },
];
// .Net
export const DotNet = [
  {
    text: ".NET",
    link: "/docs/Backend/DotNet/index.md",
    items: [
      {
        "link": "/docs/Backend/DotNet/Basic/index.md",
        "text": ".NET 基础语法"
      },
      {
        "link": "/docs/Backend/DotNet/Advanced/index.md",
        "text": "进阶语法"
      },
      {
        "link": "/docs/Backend/DotNet/DotNet5/index.md",
        "text": ".Net5"
      },
      {
        "link": "/docs/Backend/DotNet/WebApiNet6/index.md",
        "text": "WebApi-Net6"
      },
    ]
  }
];
export const Java = [
  {
    text: "Java",
    link: "/docs/Backend/Java/index.md",
    items: [
      {
        text: "JavaSE",
        link: "/docs/Backend/Java/JavaSE/index.md",
        collapsed: true,
        items: [
          { text: "Java 概述", link: "/docs/Backend/Java/JavaSE/Overview/index.md" },
          { text: "环境搭建", link: "/docs/Backend/Java/JavaSE/Environment/index.md" },
          { text: "基础语法", link: "/docs/Backend/Java/JavaSE/BasicSyntax/index.md" },
          { text: "面向对象", link: "/docs/Backend/Java/JavaSE/ObjectOriented/index.md" },
          { text: "面向对象核心（OOP）", link: "/docs/Backend/Java/JavaSE/OOP/index.md" },
          { text: "常用类", link: "/docs/Backend/Java/JavaSE/CommonClasses/index.md" },
          {
            text: "集合框架",
            link: "/docs/Backend/Java/JavaSE/Collection/index.md",
            collapsed: true,
            items: [
              { text: "集合框架总览", link: "/docs/Backend/Java/JavaSE/Collection/Overview/index.md" },
              { text: "List 接口与实现", link: "/docs/Backend/Java/JavaSE/Collection/List/index.md" },
              { text: "Set 接口与实现", link: "/docs/Backend/Java/JavaSE/Collection/Set/index.md" },
              { text: "Map 接口与实现", link: "/docs/Backend/Java/JavaSE/Collection/Map/index.md" },
              { text: "迭代与遍历", link: "/docs/Backend/Java/JavaSE/Collection/Iteration/index.md" },
              { text: "排序与比较器", link: "/docs/Backend/Java/JavaSE/Collection/SortCompare/index.md" },
              { text: "并发集合", link: "/docs/Backend/Java/JavaSE/Collection/Concurrent/index.md" },
              { text: "源码要点", link: "/docs/Backend/Java/JavaSE/Collection/Source/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/Collection/FAQ/index.md" },
            ],
          },
          {
            text: "IO / NIO",
            link: "/docs/Backend/Java/JavaSE/IO/index.md",
            collapsed: true,
            items: [
              { text: "文件 IO：File 与 Path/Files", link: "/docs/Backend/Java/JavaSE/IO/FileIO/index.md" },
              { text: "字节流：InputStream 与 OutputStream", link: "/docs/Backend/Java/JavaSE/IO/ByteStream/index.md" },
              { text: "字符流：Reader 与 Writer", link: "/docs/Backend/Java/JavaSE/IO/CharacterStream/index.md" },
              { text: "NIO 核心概念", link: "/docs/Backend/Java/JavaSE/IO/NIO/index.md" },
              { text: "Channel 与 Buffer 详解", link: "/docs/Backend/Java/JavaSE/IO/ChannelBuffer/index.md" },
              { text: "Selector 与多路复用", link: "/docs/Backend/Java/JavaSE/IO/Selector/index.md" },
              { text: "网络 IO 模型：BIO/NIO/AIO", link: "/docs/Backend/Java/JavaSE/IO/NetworkIO/index.md" },
              { text: "实战：NIO 文件传输服务器", link: "/docs/Backend/Java/JavaSE/IO/Practice/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/IO/FAQ/index.md" },
            ],
          },
          {
            text: "反射与注解",
            link: "/docs/Backend/Java/JavaSE/Reflection/index.md",
            collapsed: true,
            items: [
              { text: "反射概述与 Class 对象", link: "/docs/Backend/Java/JavaSE/Reflection/Overview/index.md" },
              { text: "字段与方法反射", link: "/docs/Backend/Java/JavaSE/Reflection/FieldsMethods/index.md" },
              { text: "构造器与对象创建", link: "/docs/Backend/Java/JavaSE/Reflection/Constructor/index.md" },
              { text: "动态代理", link: "/docs/Backend/Java/JavaSE/Reflection/DynamicProxy/index.md" },
              { text: "注解：定义与使用", link: "/docs/Backend/Java/JavaSE/Reflection/Annotation/index.md" },
              { text: "注解处理器（APT）", link: "/docs/Backend/Java/JavaSE/Reflection/AnnotationProcessor/index.md" },
              { text: "实战：注解驱动简易 ORM", link: "/docs/Backend/Java/JavaSE/Reflection/Practice/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/Reflection/FAQ/index.md" },
            ],
          },
          {
            text: "函数式编程",
            link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/index.md",
            collapsed: true,
            items: [
              { text: "Lambda 表达式", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/Lambda/index.md" },
              { text: "函数式接口与方法引用", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/FunctionalInterface/index.md" },
              { text: "Stream 基础：创建与流水线", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/StreamBasic/index.md" },
              { text: "Stream 进阶：映射、归约与并行", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/StreamAdvanced/index.md" },
              { text: "Optional：优雅处理空值", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/Optional/index.md" },
              { text: "Collectors 收集器详解", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/Collectors/index.md" },
              { text: "实战：订单统计与数据处理", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/Practice/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/FunctionalProgramming/FAQ/index.md" },
            ],
          },
          {
            text: "Java 并发",
            link: "/docs/Backend/Java/JavaSE/Multithreading/index.md",
            collapsed: true,
            items: [
              { text: "线程基础", link: "/docs/Backend/Java/JavaSE/Multithreading/ThreadBasic/index.md" },
              { text: "线程池", link: "/docs/Backend/Java/JavaSE/Multithreading/ThreadPool/index.md" },
              { text: "synchronized 与 Lock", link: "/docs/Backend/Java/JavaSE/Multithreading/SynchronizedLock/index.md" },
              { text: "volatile 与内存可见性", link: "/docs/Backend/Java/JavaSE/Multithreading/Volatile/index.md" },
              { text: "并发工具类", link: "/docs/Backend/Java/JavaSE/Multithreading/ConcurrentUtils/index.md" },
              { text: "CompletableFuture 异步编排", link: "/docs/Backend/Java/JavaSE/Multithreading/CompletableFuture/index.md" },
              { text: "ThreadLocal 详解", link: "/docs/Backend/Java/JavaSE/Multithreading/ThreadLocal/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/Multithreading/FAQ/index.md" },
            ],
          },
          {
            text: "JVM 基础",
            link: "/docs/Backend/Java/JavaSE/JVM/index.md",
            collapsed: true,
            items: [
              { text: "内存结构", link: "/docs/Backend/Java/JavaSE/JVM/MemoryStructure/index.md" },
              { text: "对象创建与内存布局", link: "/docs/Backend/Java/JavaSE/JVM/ObjectLayout/index.md" },
              { text: "类加载机制", link: "/docs/Backend/Java/JavaSE/JVM/ClassLoading/index.md" },
              { text: "GC 算法", link: "/docs/Backend/Java/JavaSE/JVM/GcAlgorithm/index.md" },
              { text: "垃圾收集器", link: "/docs/Backend/Java/JavaSE/JVM/GcCollector/index.md" },
              { text: "JVM 调优参数", link: "/docs/Backend/Java/JavaSE/JVM/Tuning/index.md" },
              { text: "故障排查", link: "/docs/Backend/Java/JavaSE/JVM/Troubleshoot/index.md" },
              { text: "常见问题与最佳实践", link: "/docs/Backend/Java/JavaSE/JVM/FAQ/index.md" },
            ],
          },
        ],
      },
      {
        text: "框架",
        link: "/docs/Backend/Java/Frame/index.md",
        collapsed: true,
        items: [
          { text: "框架基本概念", link: "/docs/Backend/Java/Frame/BasicConcept/index.md" },
          {
            text: "Spring",
            link: "/docs/Backend/Java/Frame/Spring/index.md",
            collapsed: true,
            items: [
              { text: "Spring 5", link: "/docs/Backend/Java/Frame/Spring/Spring5/index.md" },
              { text: "Spring 6", link: "/docs/Backend/Java/Frame/Spring/Spring6/index.md", collapsed: true, items: [
                { text: "Spring 整合 Druid", link: "/docs/Backend/Java/Frame/Spring/Spring6/Integration/Druid/index.md" },
                { text: "单元测试：JUnit", link: "/docs/Backend/Java/Frame/Spring/Spring6/Integration/Junit/index.md" },
                { text: "SSM 整合", link: "/docs/Backend/Java/Frame/Spring/Spring6/Integration/SSM/index.md" },
                { text: "Spring 整合框架", link: "/docs/Backend/Java/Frame/Spring/Spring6/Integration/index.md" },
              ] },
            ],
          },
          { text: "Spring MVC", link: "/docs/Backend/Java/Frame/SpringMVC/index.md" },
          {
            text: "Spring Boot（版本总览）",
            link: "/docs/Backend/Java/Frame/SpringBoot/index.md",
            collapsed: true,
            items: [
              {
                text: "通用指南",
                link: "/docs/Backend/Java/Frame/SpringBoot/Common/index.md",
                collapsed: true,
                items: [
                  { text: "Spring Boot 概述与版本", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Overview/index.md" },
                  { text: "项目搭建", link: "/docs/Backend/Java/Frame/SpringBoot/Common/CreateProject/index.md" },
                  { text: "配置与 Profile", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Configuration/index.md" },
                  { text: "Web 开发", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Web/index.md" },
                  { text: "数据访问", link: "/docs/Backend/Java/Frame/SpringBoot/Common/DataAccess/index.md" },
                  { text: "REST API", link: "/docs/Backend/Java/Frame/SpringBoot/Common/RestAPI/index.md" },
                  { text: "异常处理", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Exception/index.md" },
                  { text: "测试", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Testing/index.md" },
                  { text: "部署", link: "/docs/Backend/Java/Frame/SpringBoot/Common/Deploy/index.md" },
                  { text: "常见问题与最佳实践", link: "/docs/Backend/Java/Frame/SpringBoot/Common/FAQ/index.md" },
                ],
              },
              { text: "Spring Boot 2.x", link: "/docs/Backend/Java/Frame/SpringBoot/v2/index.md", collapsed: true, items: [
                { text: "SpringBoot 自定义Starter", link: "/docs/Backend/Java/Frame/SpringBoot/v2/CustomStarter/index.md" },
                { text: "SpringBoot整合Mybatis", link: "/docs/Backend/Java/Frame/SpringBoot/v2/Integration/MyBatis/index.md" },
                { text: "SpringBoot集成knife4j", link: "/docs/Backend/Java/Frame/SpringBoot/v2/Integration/Swagger/index.md" },
                { text: "SpringBoot 整合框架", link: "/docs/Backend/Java/Frame/SpringBoot/v2/Integration/index.md" },
              ] },
              { text: "Spring Boot 3.x", link: "/docs/Backend/Java/Frame/SpringBoot/v3/index.md", collapsed: true, items: [
                { text: "SpringBoot 数据访问", link: "/docs/Backend/Java/Frame/SpringBoot/v3/DataAccess/index.md" },
                { text: "SpringBoot 整合 AOP", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/AOP/index.md" },
                { text: "SpringBoot 整合 Druid", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Druid/index.md" },
                { text: "SpringBoot 整合 Elasticsearch", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Elasticsearch/index.md" },
                { text: "SpringBoot 整合 JDBC", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/JDBC/index.md" },
                { text: "SpringBoot 整合 Junit", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Junit/index.md" },
                { text: "SpringBoot 整合 Kafka", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Kafka/index.md" },
                { text: "SpringBoot 整合 MyBatis", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/MyBatis/index.md" },
                { text: "SpringBoot 整合 PageHelper", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/PageHelper/index.md" },
                { text: "SpringBoot 整合 RabbitMQ", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/RabbitMQ/index.md" },
                { text: "SpringBoot 整合 Redis", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Redis/index.md" },
                { text: "SpringBoot 整合 RocketMQ", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/RocketMQ/index.md" },
                { text: "SpringBoot 整合 spring-retry", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/SpringRetry/index.md" },
                { text: "SpringBoot 整合 Spring Security", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/SpringSecurity/index.md" },
                { text: "SpringBoot 整合 Swagger", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Swagger/index.md" },
                { text: "SpringBoot 整合 Thymeleaf", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/Thymeleaf/index.md" },
                { text: "SpringBoot 整合框架", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/index.md" },
                { text: "SpringBoot 整合 screw", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Integration/screw/index.md" },
                { text: "SpringBoot 远程调用", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Remote/index.md" },
                { text: "SpringBoot 3 变化与新特性", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Diff/index.md" },
                { text: "SpringBoot 邮件发送", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Email/index.md" },
                { text: "SpringBoot 重试", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Retry/index.md" },
                { text: "SpringBoot Web开发", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/index.md", collapsed: true, items: [
                  { text: "单体项目跨域问题", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/CORS/index.md" },
                  { text: "拦截器", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/Interceptor/index.md" },
                  { text: "路径匹配", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/Path/index.md" },
                  { text: "静态资源访问", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/StaticResource/index.md" },
                  { text: "参数校验", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/Validation/index.md" },
                  { text: "国际化", link: "/docs/Backend/Java/Frame/SpringBoot/v3/Web/i18n/index.md" },
                ] },
              ] },
              { text: "Spring Boot 4.x（当前稳定版）", link: "/docs/Backend/Java/Frame/SpringBoot/v4/index.md" },
            ],
          },
          {
            text: "Spring Security",
            link: "/docs/Backend/Java/Frame/SpringSecurity/index.md",
            collapsed: true,
            items: [
              { text: "Spring Security 7.x（当前主线）", link: "/docs/Backend/Java/Frame/SpringSecurity/v7/index.md" },
              { text: "Spring Security 6.x（上一代）", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/index.md", collapsed: true, items: [
                { text: "Spring Security 认证", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/Authentication/index.md" },
                { text: "Spring Security 授权", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/Authorization/index.md" },
                { text: "Spring Security 构建入门程序", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/BasicProgram/index.md" },
                { text: "Spring Security 其他配置", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/Other/index.md" },
                { text: "Spring Security 内部机制", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/Principle/index.md" },
                { text: "Spring Security6-Spring", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/Spring/index.md" },
              ] },
              { text: "Spring Security 6 · 基于 SpringBoot", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/index.md", collapsed: true, items: [
                { text: "Spring Security 认证", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/Authentication/index.md" },
                { text: "Spring Security 授权", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/Authorization/index.md" },
                { text: "Spring Security 构建入门程序", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/BasicProgram/index.md" },
                { text: "Spring Security 其他配置", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/Other/index.md" },
                { text: "Spring Security 内部机制", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/Principle/index.md" },
              ] },
              { text: "Spring Security 6 · 会话（Session）", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/SpringBoot/Session/index.md" },
              { text: "Spring Security 6 · JWT", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/JWT/index.md" },
              { text: "Spring Security 6 · OAuth2", link: "/docs/Backend/Java/Frame/SpringSecurity/v6/OAuth2/index.md" },
              { text: "Spring Security 5.x（仅存量）", link: "/docs/Backend/Java/Frame/SpringSecurity/v5/index.md" },
            ],
          },
          {
            text: "Spring Cloud",
            link: "/docs/Backend/Java/Frame/SpringCloud/index.md",
            collapsed: true,
            items: [
              { text: "Spring Cloud 2020（仅存量）", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2020/Overview/index.md" },
              { text: "Spring Cloud 2020 · Alibaba", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2020/Alibaba/index.md" },
              { text: "Spring Cloud 2022（仅存量）", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2022/Overview/index.md" },
              { text: "Spring Cloud 2022 · Alibaba", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2022/Alibaba/index.md" },
            { text: "Spring Cloud 2020（Ilford）· 历史版本入口", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2020/index.md" },
            { text: "Spring Cloud 2022（Kilburn）· 历史版本入口", link: "/docs/Backend/Java/Frame/SpringCloud/SpringCloud2022/index.md" },
          ],
          },
          { text: "MyBatis", link: "/docs/Backend/Java/Frame/MyBatis/index.md", collapsed: true, items: [
            { text: "MyBatis 表结构专题", link: "/docs/Backend/Java/Frame/MyBatis/Table/index.md" },
          ] },
          { text: "MyBatis-Plus", link: "/docs/Backend/Java/Frame/MyBatisPlus/index.md", collapsed: true, items: [
            { text: "listObjs() 方法", link: "/docs/Backend/Java/Frame/MyBatisPlus/Methods/ListObjs/index.md" },
            { text: "常用方法解析", link: "/docs/Backend/Java/Frame/MyBatisPlus/Methods/index.md" },
            { text: "Mybatis-Plus简介", link: "/docs/Backend/Java/Frame/MyBatisPlus/Overview/index.md" },
            { text: "Mybatis-Plus", link: "/docs/Backend/Java/Frame/MyBatisPlus/Spring/index.md" },
            { text: "Mybatis-Plus (SpringBoot)", link: "/docs/Backend/Java/Frame/MyBatisPlus/SpringBoot/index.md" },
          ] },
          { text: "MyBatis-Flex", link: "/docs/Backend/Java/Frame/MyBatis-Flex/index.md" },
          { text: "Sa-Token", link: "/docs/Backend/Java/Frame/Sa-token/index.md" },
          {
            text: "LangChain4j",
            link: "/docs/Backend/Java/Frame/Langchain4j/index.md",
            collapsed: true,
            items: [
              { text: "LangChain4j 概述", link: "/docs/Backend/Java/Frame/Langchain4j/Overview/index.md" },
              { text: "快速开始", link: "/docs/Backend/Java/Frame/Langchain4j/QuickStart/index.md" },
              { text: "大模型平台", link: "/docs/Backend/Java/Frame/Langchain4j/Platform/index.md" },
              { text: "构建入门程序", link: "/docs/Backend/Java/Frame/Langchain4j/BasicProgram/index.md" },
              { text: "核心概念", link: "/docs/Backend/Java/Frame/Langchain4j/Concepts/index.md" },
              { text: "大语言模型集成", link: "/docs/Backend/Java/Frame/Langchain4j/LlmIntegration/index.md" },
              { text: "国产大模型集成", link: "/docs/Backend/Java/Frame/Langchain4j/NationalModels/index.md" },
              { text: "提示词模板", link: "/docs/Backend/Java/Frame/Langchain4j/PromptTemplate/index.md" },
              { text: "内存管理", link: "/docs/Backend/Java/Frame/Langchain4j/MemoryManagement/index.md" },
              { text: "链式调用", link: "/docs/Backend/Java/Frame/Langchain4j/Chain/index.md" },
              { text: "工具调用", link: "/docs/Backend/Java/Frame/Langchain4j/Tools/index.md" },
              { text: "流式响应", link: "/docs/Backend/Java/Frame/Langchain4j/Streaming/index.md" },
              { text: "检索增强生成 RAG", link: "/docs/Backend/Java/Frame/Langchain4j/Rag/index.md" },
              { text: "整合 Spring Boot", link: "/docs/Backend/Java/Frame/Langchain4j/SpringBoot/index.md" },
              { text: "常见错误", link: "/docs/Backend/Java/Frame/Langchain4j/Error/index.md" },
            ],
          },
        ],
      },
      { text: "其他", link: "/docs/Backend/Java/Others/index.md" },
    ],
  },
];
export const Auth = [
  {
    text: "认证与授权",
    link: "/docs/Backend/Auth/index.md",
    items: [
      { text: "认证与授权概述", link: "/docs/Backend/Auth/index.md" },
      { text: "会话与 Cookie", link: "/docs/Backend/Auth/Session/index.md" },
      { text: "JWT 深入", link: "/docs/Backend/Auth/Jwt/index.md" },
      { text: "OAuth 2.1 与 OIDC", link: "/docs/Backend/Auth/Oauth2/index.md" },
      { text: "单点登录（SSO）", link: "/docs/Backend/Auth/Sso/index.md" },
      { text: "权限模型", link: "/docs/Backend/Auth/Authorization/index.md" },
      { text: "服务端落地", link: "/docs/Backend/Auth/Implementation/index.md" },
      { text: "安全最佳实践", link: "/docs/Backend/Auth/Security/index.md" },
      { text: "版本与兼容矩阵", link: "/docs/Backend/Auth/Version/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/Auth/FAQ/index.md" },
    ],
  },
];
export const MessageQueue = [
  {
    text: "消息队列",
    link: "/docs/Backend/MessageQueue/index.md",
    items: [
      { text: "概念与选型", link: "/docs/Backend/MessageQueue/Overview/index.md" },
      {
        text: "Kafka 深入",
        link: "/docs/Backend/MessageQueue/Kafka/index.md",
        collapsed: true,
        items: [
          { text: "Kafka 概述", link: "/docs/Backend/MessageQueue/Kafka/index.md" },
          { text: "版本演进与迁移", link: "/docs/Backend/MessageQueue/Kafka/Version/index.md" },
          { text: "架构与存储原理", link: "/docs/Backend/MessageQueue/Kafka/Architecture/index.md" },
          { text: "分区与副本机制", link: "/docs/Backend/MessageQueue/Kafka/PartitionReplica/index.md" },
          { text: "生产者深入", link: "/docs/Backend/MessageQueue/Kafka/Producer/index.md" },
          { text: "消费者与消费组深入", link: "/docs/Backend/MessageQueue/Kafka/Consumer/index.md" },
          { text: "可靠性与 Exactly-Once", link: "/docs/Backend/MessageQueue/Kafka/Reliability/index.md" },
          { text: "集群部署、运维与监控", link: "/docs/Backend/MessageQueue/Kafka/Cluster/index.md" },
          { text: "实战：订单事件管道", link: "/docs/Backend/MessageQueue/Kafka/Practice/index.md" },
          { text: "常见问题与最佳实践", link: "/docs/Backend/MessageQueue/Kafka/FAQ/index.md" },
        ],
      },
      { text: "RabbitMQ 入门", link: "/docs/Backend/MessageQueue/RabbitMQ/index.md" },
      { text: "可靠投递", link: "/docs/Backend/MessageQueue/Reliability/index.md" },
      { text: "消费幂等", link: "/docs/Backend/MessageQueue/Idempotency/index.md" },
      { text: "集群部署", link: "/docs/Backend/MessageQueue/Cluster/index.md" },
      { text: "对比总结", link: "/docs/Backend/MessageQueue/Comparison/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/MessageQueue/FAQ/index.md" },
    ],
  },
];
export const Microservices = [
  {
    text: "微服务",
    link: "/docs/Backend/Microservices/index.md",
    items: [
      { text: "概述与服务拆分", link: "/docs/Backend/Microservices/Overview/index.md" },
      { text: "注册中心", link: "/docs/Backend/Microservices/Registry/index.md" },
      { text: "配置中心", link: "/docs/Backend/Microservices/ConfigCenter/index.md" },
      { text: "API 网关", link: "/docs/Backend/Microservices/Gateway/index.md" },
      { text: "负载均衡", link: "/docs/Backend/Microservices/LoadBalance/index.md" },
      { text: "熔断限流与降级", link: "/docs/Backend/Microservices/CircuitBreaker/index.md" },
      { text: "链路追踪", link: "/docs/Backend/Microservices/Tracing/index.md" },
      {
        text: "分布式事务",
        link: "/docs/Backend/Microservices/DistributedTransaction/index.md",
        collapsed: true,
        items: [
          { text: "分布式事务概述", link: "/docs/Backend/Microservices/DistributedTransaction/index.md" },
          { text: "一致性基础与事务边界", link: "/docs/Backend/Microservices/DistributedTransaction/Consistency/index.md" },
          { text: "2PC 与 XA", link: "/docs/Backend/Microservices/DistributedTransaction/TwoPhaseCommit/index.md" },
          { text: "TCC", link: "/docs/Backend/Microservices/DistributedTransaction/TCC/index.md" },
          { text: "SAGA", link: "/docs/Backend/Microservices/DistributedTransaction/Saga/index.md" },
          { text: "本地消息表与事务消息", link: "/docs/Backend/Microservices/DistributedTransaction/MessageTable/index.md" },
          { text: "Seata 事务框架", link: "/docs/Backend/Microservices/DistributedTransaction/Seata/index.md" },
          { text: "Seata 1.x 存档（仅存量）", link: "/docs/Backend/Microservices/DistributedTransaction/Seata/Seata1/index.md" },
          { text: "实战：订单-库存-账户一致性", link: "/docs/Backend/Microservices/DistributedTransaction/Practice/index.md" },
          { text: "常见问题与最佳实践", link: "/docs/Backend/Microservices/DistributedTransaction/FAQ/index.md" },
        ],
      },
      { text: "实战：订单库存账户微服务", link: "/docs/Backend/Microservices/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/Microservices/FAQ/index.md" },
    ],
  },
];
export const GatewayDeep = [
  {
    text: "网关深入",
    link: "/docs/Backend/GatewayDeep/index.md",
    items: [
      { text: "概述：四条边界", link: "/docs/Backend/GatewayDeep/Overview/index.md" },
      { text: "Kong 深入", link: "/docs/Backend/GatewayDeep/Kong/index.md" },
      { text: "APISIX 深入", link: "/docs/Backend/GatewayDeep/APISIX/index.md" },
      { text: "插件开发", link: "/docs/Backend/GatewayDeep/Plugin/index.md" },
      { text: "流量治理与灰度", link: "/docs/Backend/GatewayDeep/TrafficManagement/index.md" },
      { text: "网关可观测", link: "/docs/Backend/GatewayDeep/Observability/index.md" },
      { text: "网关安全", link: "/docs/Backend/GatewayDeep/Security/index.md" },
      { text: "实战：生产级网关", link: "/docs/Backend/GatewayDeep/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/GatewayDeep/FAQ/index.md" },
    ],
  },
];
export const SpringCloud = [
  {
    text: "Spring Cloud",
    link: "/docs/Backend/SpringCloud/index.md",
    items: [
      { text: "Spring Cloud 概述", link: "/docs/Backend/SpringCloud/Overview/index.md" },
      { text: "版本选择与演进", link: "/docs/Backend/SpringCloud/Version/index.md", collapsed: true, items: [
        { text: "Spring Cloud 2025.1.x（Oakwood，当前稳定版）", link: "/docs/Backend/SpringCloud/Version/2025-1/index.md" },
      ] },
      { text: "环境搭建与项目脚手架", link: "/docs/Backend/SpringCloud/Environment/index.md" },
      { text: "服务注册与发现", link: "/docs/Backend/SpringCloud/Discovery/index.md" },
      { text: "服务调用：OpenFeign 与负载均衡", link: "/docs/Backend/SpringCloud/OpenFeign/index.md" },
      { text: "API 网关：Spring Cloud Gateway", link: "/docs/Backend/SpringCloud/Gateway/index.md" },
      { text: "配置中心与动态刷新", link: "/docs/Backend/SpringCloud/ConfigCenter/index.md" },
      { text: "熔断限流与降级", link: "/docs/Backend/SpringCloud/CircuitBreaker/index.md" },
      { text: "链路追踪与可观测性", link: "/docs/Backend/SpringCloud/Tracing/index.md" },
      { text: "消息驱动：Spring Cloud Stream", link: "/docs/Backend/SpringCloud/Stream/index.md" },
      { text: "实战：Nacos + 网关 + OpenFeign", link: "/docs/Backend/SpringCloud/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/SpringCloud/FAQ/index.md" },
    ],
  },
];
export const DesignPatterns = [
  {
    text: "设计模式",
    link: "/docs/Backend/DesignPatterns/index.md",
    items: [
      { text: "设计原则", link: "/docs/Backend/DesignPatterns/Principles/index.md" },
      { text: "创建型模式", link: "/docs/Backend/DesignPatterns/Creational/index.md" },
      { text: "结构型模式", link: "/docs/Backend/DesignPatterns/Structural/index.md" },
      { text: "行为型模式", link: "/docs/Backend/DesignPatterns/Behavioral/index.md" },
      { text: "框架中的应用", link: "/docs/Backend/DesignPatterns/FrameworkUsage/index.md" },
      { text: "JDK 源码中的设计模式", link: "/docs/Backend/DesignPatterns/JdkPatterns/index.md" },
      { text: "现代 Java 与设计模式", link: "/docs/Backend/DesignPatterns/ModernJava/index.md" },
      { text: "反模式与过度设计", link: "/docs/Backend/DesignPatterns/AntiPatterns/index.md" },
      { text: "重构实战：安全地改代码", link: "/docs/Backend/DesignPatterns/RefactorPractice/index.md" },
      { text: "实战案例", link: "/docs/Backend/DesignPatterns/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/DesignPatterns/FAQ/index.md" },
    ],
  },
];
export const NetworkProgramming = [
  {
    text: "网络编程",
    link: "/docs/Backend/NetworkProgramming/index.md",
    items: [
      { text: "网络分层与 TCP/IP 基础", link: "/docs/Backend/NetworkProgramming/Overview/index.md" },
      { text: "TCP 与 UDP 详解", link: "/docs/Backend/NetworkProgramming/TCPUDP/index.md" },
      { text: "HTTP 与 HTTPS 协议", link: "/docs/Backend/NetworkProgramming/HttpHttps/index.md" },
      { text: "Socket 与 IO 模型", link: "/docs/Backend/NetworkProgramming/SocketIO/index.md" },
      { text: "Netty 入门", link: "/docs/Backend/NetworkProgramming/Netty/index.md" },
      { text: "Netty 进阶：线程模型与性能调优", link: "/docs/Backend/NetworkProgramming/NettyAdvanced/index.md" },
      { text: "虚拟线程与高并发模型", link: "/docs/Backend/NetworkProgramming/VirtualThread/index.md" },
      { text: "自定义协议设计", link: "/docs/Backend/NetworkProgramming/ProtocolDesign/index.md" },
      { text: "粘包拆包与编解码", link: "/docs/Backend/NetworkProgramming/StickyHalf/index.md" },
      { text: "性能基准与压测", link: "/docs/Backend/NetworkProgramming/BenchmarkPractice/index.md" },
      { text: "实战：Netty 聊天服务器", link: "/docs/Backend/NetworkProgramming/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/NetworkProgramming/FAQ/index.md" },
    ],
  },
];
export const HighPerformanceJava = [
  {
    text: "高性能 Java",
    link: "/docs/Backend/HighPerformanceJava/index.md",
    items: [
      { text: "性能工程全景：指标口径与优化决策", link: "/docs/Backend/HighPerformanceJava/Overview/index.md" },
      { text: "JMH 基准测试", link: "/docs/Backend/HighPerformanceJava/JmhBenchmark/index.md" },
      { text: "JIT 与分层编译", link: "/docs/Backend/HighPerformanceJava/JitCompiler/index.md" },
      { text: "对象布局：从对象头到紧凑对象头", link: "/docs/Backend/HighPerformanceJava/MemoryLayout/index.md" },
      { text: "分配与内存效率", link: "/docs/Backend/HighPerformanceJava/AllocationOptimize/index.md" },
      { text: "锁与并发原语的性能", link: "/docs/Backend/HighPerformanceJava/LockOptimize/index.md" },
      { text: "剖析工具链：JFR 与 async-profiler", link: "/docs/Backend/HighPerformanceJava/Profiling/index.md" },
      { text: "实战：把慢接口的 P99 打下来", link: "/docs/Backend/HighPerformanceJava/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/HighPerformanceJava/FAQ/index.md" },
    ],
  },
];
export const Go = [
  {
    text: "Go",
    link: "/docs/Backend/Go/index.md",
    items: [
      { text: "Go 概述", link: "/docs/Backend/Go/Overview/index.md" },
      { text: "Go 环境搭建", link: "/docs/Backend/Go/Environment/index.md" },
      { text: "Go 基础语法", link: "/docs/Backend/Go/BasicSyntax/index.md" },
      { text: "Go 函数、方法与接口", link: "/docs/Backend/Go/Functions/index.md" },
      { text: "Go 集合：数组、切片与映射", link: "/docs/Backend/Go/Collections/index.md" },
      {
        text: "语言进阶",
        collapsed: true,
        items: [
          { text: "Go 泛型", link: "/docs/Backend/Go/Generics/index.md" },
          { text: "Go 并发模型", link: "/docs/Backend/Go/Concurrency/index.md" },
          { text: "Go 错误处理与 panic", link: "/docs/Backend/Go/ErrorHandling/index.md" },
          { text: "Go 包与模块管理", link: "/docs/Backend/Go/Modules/index.md" },
        ],
      },
      {
        text: "应用与交付",
        collapsed: true,
        items: [
          { text: "Go Web 开发", link: "/docs/Backend/Go/WebDev/index.md" },
          { text: "实战：短链服务", link: "/docs/Backend/Go/Practice/index.md" },
          { text: "Go 常见问题与最佳实践", link: "/docs/Backend/Go/FAQ/index.md" },
        ],
      },
    ],
  },
];
export const GoMicroservices = [
  {
    text: "Go 微服务",
    link: "/docs/Backend/GoMicroservices/index.md",
    items: [
      { text: "Go 微服务概述与选型", link: "/docs/Backend/GoMicroservices/Overview/index.md" },
      { text: "gRPC 与 Protobuf 工程化", link: "/docs/Backend/GoMicroservices/GRPC/index.md" },
      { text: "服务治理：注册发现到可观测", link: "/docs/Backend/GoMicroservices/Governance/index.md" },
      { text: "实战：订单服务", link: "/docs/Backend/GoMicroservices/Practice/index.md" },
    ],
  },
];
export const PythonWeb = [
  {
    text: "Python Web 框架",
    link: "/docs/Backend/PythonWeb/index.md",
    items: [
      { text: "框架选型：FastAPI / Django / Flask", link: "/docs/Backend/PythonWeb/Overview/index.md" },
      { text: "FastAPI 进阶：类型、异步与依赖注入", link: "/docs/Backend/PythonWeb/FastAPI/index.md" },
      { text: "数据层：SQLAlchemy 2.0 与 Alembic", link: "/docs/Backend/PythonWeb/DataLayer/index.md" },
      { text: "实战：可部署的 API 服务", link: "/docs/Backend/PythonWeb/Practice/index.md" },
    ],
  },
];
export const Python = [
  {
    text: "Python",
    link: "/docs/Backend/Python/index.md",
    items: [
      { text: "环境管理", link: "/docs/Backend/Python/Environment/index.md" },
      { text: "装饰器", link: "/docs/Backend/Python/Decorator/index.md" },
      { text: "异步编程", link: "/docs/Backend/Python/Async/index.md" },
      { text: "常用第三方库", link: "/docs/Backend/Python/CommonLibs/index.md" },
    ],
  },
];
export const Ecommerce = [
  {
    text: "电商系统设计",
    link: "/docs/Backend/Ecommerce/index.md",
    items: [
      { text: "电商系统全景与核心链路", link: "/docs/Backend/Ecommerce/Overview/index.md" },
      { text: "商品与领域建模", link: "/docs/Backend/Ecommerce/DomainModeling/index.md" },
      { text: "购物车与价格计算", link: "/docs/Backend/Ecommerce/Cart/index.md" },
      { text: "订单状态机", link: "/docs/Backend/Ecommerce/OrderStateMachine/index.md" },
      { text: "库存模型与超卖防护", link: "/docs/Backend/Ecommerce/Inventory/index.md" },
      { text: "支付、幂等与对账", link: "/docs/Backend/Ecommerce/Payment/index.md" },
      { text: "秒杀与流量治理", link: "/docs/Backend/Ecommerce/FlashSale/index.md" },
      { text: "常见问题与排错", link: "/docs/Backend/Ecommerce/FAQ/index.md" },
    ],
  },
];
export const DDD = [
  {
    text: "领域驱动设计",
    link: "/docs/Backend/DDD/index.md",
    items: [
      { text: "DDD 概述", link: "/docs/Backend/DDD/Overview/index.md" },
      { text: "战略设计", link: "/docs/Backend/DDD/StrategicDesign/index.md" },
      { text: "战术设计", link: "/docs/Backend/DDD/TacticalDesign/index.md" },
      { text: "聚合设计", link: "/docs/Backend/DDD/Aggregate/index.md" },
      { text: "仓储与持久化", link: "/docs/Backend/DDD/Repository/index.md" },
      { text: "领域事件", link: "/docs/Backend/DDD/DomainEvent/index.md" },
      { text: "落地架构", link: "/docs/Backend/DDD/Architecture/index.md" },
      { text: "实战：博客平台文章发布域", link: "/docs/Backend/DDD/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/DDD/FAQ/index.md" },
    ],
  },
];
export const WorkflowEngine = [
  {
    text: "工作流与规则引擎",
    link: "/docs/Backend/WorkflowEngine/index.md",
    items: [
      { text: "总览：三层能力与选型边界", link: "/docs/Backend/WorkflowEngine/Overview/index.md" },
      { text: "BPMN 2.0 建模", link: "/docs/Backend/WorkflowEngine/Modeling/index.md" },
      { text: "Flowable 引擎深入", link: "/docs/Backend/WorkflowEngine/Flowable/index.md" },
      { text: "审批流设计", link: "/docs/Backend/WorkflowEngine/ApprovalFlow/index.md" },
      { text: "Drools 规则引擎", link: "/docs/Backend/WorkflowEngine/Drools/index.md" },
      { text: "规则引擎选型与轻量替代", link: "/docs/Backend/WorkflowEngine/RuleEngine/index.md" },
      { text: "与业务系统集成", link: "/docs/Backend/WorkflowEngine/Integration/index.md" },
      { text: "实战：投稿—审核—发布", link: "/docs/Backend/WorkflowEngine/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/WorkflowEngine/FAQ/index.md" },
    ],
  },
];

export const DistributedCache = [
  {
    text: "分布式缓存深入",
    link: "/docs/Backend/DistributedCache/index.md",
    items: [
      { text: "总览：缓存的四条边界", link: "/docs/Backend/DistributedCache/Overview/index.md" },
      { text: "拓扑与路由", link: "/docs/Backend/DistributedCache/Topology/index.md" },
      { text: "多级缓存深入", link: "/docs/Backend/DistributedCache/MultiLevel/index.md" },
      { text: "一致性方案深入", link: "/docs/Backend/DistributedCache/Consistency/index.md" },
      { text: "热点与倾斜治理", link: "/docs/Backend/DistributedCache/HotKey/index.md" },
      { text: "缓存层韧性", link: "/docs/Backend/DistributedCache/Availability/index.md" },
      { text: "可观测与容量治理", link: "/docs/Backend/DistributedCache/Observability/index.md" },
      { text: "实战：博客平台内容缓存体系", link: "/docs/Backend/DistributedCache/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/DistributedCache/FAQ/index.md" },
    ],
  },
];

export const ReactiveProgramming = [
  {
    text: "响应式编程",
    link: "/docs/Backend/ReactiveProgramming/index.md",
    items: [
      { text: "总览：响应式的四条边界", link: "/docs/Backend/ReactiveProgramming/Overview/index.md" },
      { text: "Reactor 核心", link: "/docs/Backend/ReactiveProgramming/Reactor/index.md" },
      { text: "背压", link: "/docs/Backend/ReactiveProgramming/Backpressure/index.md" },
      { text: "WebFlux 落地", link: "/docs/Backend/ReactiveProgramming/WebFlux/index.md" },
      { text: "响应式数据访问", link: "/docs/Backend/ReactiveProgramming/DataAccess/index.md" },
      { text: "调试与排障", link: "/docs/Backend/ReactiveProgramming/Debugging/index.md" },
      { text: "实战：一次聚合查询的改造", link: "/docs/Backend/ReactiveProgramming/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/ReactiveProgramming/FAQ/index.md" },
    ],
  },
];

export const Ledger = [
  {
    text: "账务与清结算",
    link: "/docs/Backend/Ledger/index.md",
    items: [
      { text: "总览：账务系统的四条边界", link: "/docs/Backend/Ledger/Overview/index.md" },
      { text: "复式记账与账本模型", link: "/docs/Backend/Ledger/DoubleEntry/index.md" },
      { text: "账户、余额与流水", link: "/docs/Backend/Ledger/AccountModel/index.md" },
      { text: "记账幂等与一致性", link: "/docs/Backend/Ledger/Idempotency/index.md" },
      { text: "清分与结算", link: "/docs/Backend/Ledger/Settlement/index.md" },
      { text: "对账体系与差错处理", link: "/docs/Backend/Ledger/Reconciliation/index.md" },
      { text: "实战：从一笔支付到日终打平", link: "/docs/Backend/Ledger/Practice/index.md" },
      { text: "常见问题与排错", link: "/docs/Backend/Ledger/FAQ/index.md" },
    ],
  },
];

export const HighConcurrency = [
  {
    text: "高并发系统设计",
    link: "/docs/Backend/HighConcurrency/index.md",
    items: [
      { text: "总览：高并发的四条边界", link: "/docs/Backend/HighConcurrency/Overview/index.md" },
      { text: "分层防御与预算分配", link: "/docs/Backend/HighConcurrency/LayeredDefense/index.md" },
      { text: "限流：算法与分布式实现", link: "/docs/Backend/HighConcurrency/RateLimit/index.md" },
      { text: "排队与削峰", link: "/docs/Backend/HighConcurrency/QueueShaping/index.md" },
      { text: "热点识别与拆分", link: "/docs/Backend/HighConcurrency/HotspotSplit/index.md" },
      { text: "过载行为与有损服务", link: "/docs/Backend/HighConcurrency/OverloadBehavior/index.md" },
      { text: "资源隔离与并发控制", link: "/docs/Backend/HighConcurrency/Isolation/index.md" },
      { text: "实战：写接口的过载治理", link: "/docs/Backend/HighConcurrency/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/HighConcurrency/FAQ/index.md" },
    ],
  },
];

export const LegacyModernization = [
  {
    text: "遗留系统改造",
    link: "/docs/Backend/LegacyModernization/index.md",
    items: [
      { text: "总览：四条边界与改造判据", link: "/docs/Backend/LegacyModernization/Overview/index.md" },
      { text: "绞杀者模式：把替换拆成可回退的步骤", link: "/docs/Backend/LegacyModernization/Strangler/index.md" },
      { text: "防腐层：让旧模型停在一层里", link: "/docs/Backend/LegacyModernization/AntiCorruption/index.md" },
      { text: "数据迁移：双写、追平与三档校验", link: "/docs/Backend/LegacyModernization/DataMigration/index.md" },
      { text: "灰度切换：把流量当成开关", link: "/docs/Backend/LegacyModernization/TrafficCutover/index.md" },
      { text: "共存期工程：两套系统同时活着时的约束", link: "/docs/Backend/LegacyModernization/Coexistence/index.md" },
      { text: "实战：从单体到新服务的一次完整改造", link: "/docs/Backend/LegacyModernization/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/LegacyModernization/FAQ/index.md" },
    ],
  },
];

export const RealtimeCollaboration = [
  {
    text: "实时协作与冲突解决",
    link: "/docs/Backend/RealtimeCollaboration/index.md",
    items: [
      { text: "概述：三类冲突与五种一致性", link: "/docs/Backend/RealtimeCollaboration/Overview/index.md" },
      { text: "OT：操作变换与定序", link: "/docs/Backend/RealtimeCollaboration/OT/index.md" },
      { text: "CRDT：收敛的代价", link: "/docs/Backend/RealtimeCollaboration/CRDT/index.md" },
      { text: "同步协议与状态向量", link: "/docs/Backend/RealtimeCollaboration/SyncProtocol/index.md" },
      { text: "Presence：在线状态与光标", link: "/docs/Backend/RealtimeCollaboration/Presence/index.md" },
      { text: "离线优先与重放", link: "/docs/Backend/RealtimeCollaboration/Offline/index.md" },
      { text: "权限、审计与内容安全", link: "/docs/Backend/RealtimeCollaboration/Security/index.md" },
      { text: "实战：卡片描述的协作编辑", link: "/docs/Backend/RealtimeCollaboration/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/RealtimeCollaboration/FAQ/index.md" },
    ],
  },
];

export const IdempotencyStateMachine = [
  {
    text: "幂等与状态机工程",
    link: "/docs/Backend/IdempotencyStateMachine/index.md",
    items: [
      { text: "概述：两条铁律与五种失败模式", link: "/docs/Backend/IdempotencyStateMachine/Overview/index.md" },
      { text: "幂等键设计：让同一个请求只发生一次", link: "/docs/Backend/IdempotencyStateMachine/IdempotencyKey/index.md" },
      { text: "状态机建模：状态只能沿合法的边迁移", link: "/docs/Backend/IdempotencyStateMachine/StateMachine/index.md" },
      { text: "并发护栏：乐观锁、条件更新与 fencing", link: "/docs/Backend/IdempotencyStateMachine/ConcurrencyGuard/index.md" },
      { text: "补偿与对账：回不去的时候往前修", link: "/docs/Backend/IdempotencyStateMachine/Compensation/index.md" },
      { text: "重放：把历史事件再跑一遍", link: "/docs/Backend/IdempotencyStateMachine/Replay/index.md" },
      { text: "怎么测：属性测试与模型测试", link: "/docs/Backend/IdempotencyStateMachine/Testing/index.md" },
      { text: "实战：支付回调到日终对账", link: "/docs/Backend/IdempotencyStateMachine/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/IdempotencyStateMachine/FAQ/index.md" },
    ],
  },
];

export const DistributedLock = [
  {
    text: "分布式锁与选主",
    link: "/docs/Backend/DistributedLock/index.md",
    items: [
      { text: "概述：三性质与五种失效", link: "/docs/Backend/DistributedLock/Overview/index.md" },
      { text: "三种实现与安全性来源", link: "/docs/Backend/DistributedLock/Implementations/index.md" },
      { text: "租约与续期：TTL 三角", link: "/docs/Backend/DistributedLock/Lease/index.md" },
      { text: "fencing token：失锁后的闸门", link: "/docs/Backend/DistributedLock/Fencing/index.md" },
      { text: "选主与领导权", link: "/docs/Backend/DistributedLock/LeaderElection/index.md" },
      { text: "脑裂与分区", link: "/docs/Backend/DistributedLock/SplitBrain/index.md" },
      { text: "运行面：指标、演练与排查", link: "/docs/Backend/DistributedLock/Operations/index.md" },
      { text: "实战：单例任务、库存扣减与主备切换", link: "/docs/Backend/DistributedLock/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/DistributedLock/FAQ/index.md" },
    ],
  },
];

export const ContractEvolution = [
  {
    text: "契约演进与兼容",
    link: "/docs/Backend/ContractEvolution/index.md",
    items: [
      { text: "总览：四类契约面与三种破坏", link: "/docs/Backend/ContractEvolution/Overview/index.md" },
      { text: "兼容性判定：加法、语义与时序", link: "/docs/Backend/ContractEvolution/Compatibility/index.md" },
      { text: "消费者清单：谁在调用我", link: "/docs/Backend/ContractEvolution/ConsumerInventory/index.md" },
      { text: "服务端承载多版本", link: "/docs/Backend/ContractEvolution/ServerVersions/index.md" },
      { text: "库表演进：expand-contract 四阶段", link: "/docs/Backend/ContractEvolution/SchemaEvolution/index.md" },
      { text: "异步契约：消息与兼容模式", link: "/docs/Backend/ContractEvolution/AsyncContract/index.md" },
      { text: "契约门禁：让 CI 拦住破坏", link: "/docs/Backend/ContractEvolution/ContractGate/index.md" },
      { text: "下线：可执行的倒计时", link: "/docs/Backend/ContractEvolution/Sunset/index.md" },
      { text: "实战：v1 演进成 v2", link: "/docs/Backend/ContractEvolution/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/ContractEvolution/FAQ/index.md" },
    ],
  },
];

export const ObjectStorage = [
  {
    text: "文件与对象存储工程",
    link: "/docs/Backend/ObjectStorage/index.md",
    items: [
      { text: "总览：三条硬约束与四维成本", link: "/docs/Backend/ObjectStorage/Overview/index.md" },
      { text: "键空间与命名", link: "/docs/Backend/ObjectStorage/KeysLayout/index.md" },
      { text: "上传路径与预签名", link: "/docs/Backend/ObjectStorage/UploadPaths/index.md" },
      { text: "完整性校验", link: "/docs/Backend/ObjectStorage/IntegrityChecksum/index.md" },
      { text: "去重与内容寻址", link: "/docs/Backend/ObjectStorage/DedupCAS/index.md" },
      { text: "一致性与并发写", link: "/docs/Backend/ObjectStorage/ConsistencyModel/index.md" },
      { text: "生命周期与分层成本", link: "/docs/Backend/ObjectStorage/LifecycleCost/index.md" },
      { text: "访问控制与合规", link: "/docs/Backend/ObjectStorage/SecurityAccess/index.md" },
      { text: "实战：一个附件服务的端到端", link: "/docs/Backend/ObjectStorage/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ObjectStorage/FAQ/index.md" },
    ],
  },
];

export const EmailDeliverability = [
  {
    text: "邮件送达工程",
    link: "/docs/Backend/EmailDeliverability/index.md",
    items: [
      { text: "总览：三层送达与五个必失点", link: "/docs/Backend/EmailDeliverability/Overview/index.md" },
      { text: "身份三件套：SPF/DKIM/DMARC 与对齐", link: "/docs/Backend/EmailDeliverability/Authentication/index.md" },
      { text: "DNS 与密钥：记录形状与轮换", link: "/docs/Backend/EmailDeliverability/DnsAndKeys/index.md" },
      { text: "发信链路：组装、队列与投递", link: "/docs/Backend/EmailDeliverability/SendingPipeline/index.md" },
      { text: "退信与投诉：分类与重试阶梯", link: "/docs/Backend/EmailDeliverability/BounceComplaint/index.md" },
      { text: "声誉与预热：投诉率算术", link: "/docs/Backend/EmailDeliverability/ReputationWarmup/index.md" },
      { text: "收信侧：MX、网关与会话", link: "/docs/Backend/EmailDeliverability/InboundMail/index.md" },
      { text: "观测与分诊：五个口径与四张表", link: "/docs/Backend/EmailDeliverability/Observability/index.md" },
      { text: "实战：邀请邮件的端到端验收", link: "/docs/Backend/EmailDeliverability/Practice/index.md" },
      { text: "常见问题与排错", link: "/docs/Backend/EmailDeliverability/FAQ/index.md" },
    ],
  },
];

export const DistributedScheduling = [
  {
    text: "分布式调度与任务编排",
    link: "/docs/Backend/DistributedScheduling/index.md",
    items: [
      { text: "总览：四种触发语义与五个必失点", link: "/docs/Backend/DistributedScheduling/Overview/index.md" },
      { text: "Cron 语义：时区、DST 与下一次触发时间", link: "/docs/Backend/DistributedScheduling/CronSemantics/index.md" },
      { text: "调度内核：扫描、认领与执行三段式", link: "/docs/Backend/DistributedScheduling/SchedulerCore/index.md" },
      { text: "高可用：选主、分片、脑裂与 fencing", link: "/docs/Backend/DistributedScheduling/LeaderSharding/index.md" },
      { text: "misfire 与补跑：停机之后补几次", link: "/docs/Backend/DistributedScheduling/MisfireCatchup/index.md" },
      { text: "幂等与重试：一次到底算几次", link: "/docs/Backend/DistributedScheduling/IdempotentRetry/index.md" },
      { text: "依赖编排：DAG、扇出与背压", link: "/docs/Backend/DistributedScheduling/DagDependency/index.md" },
      { text: "可观测：五个口径与静默停摆", link: "/docs/Backend/DistributedScheduling/Observability/index.md" },
      { text: "实战：TeamBoard 的六类定时任务验收", link: "/docs/Backend/DistributedScheduling/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/DistributedScheduling/FAQ/index.md" },
    ],
  },
];

export const EventSourcing = [
  {
    text: "事件溯源与 CQRS",
    link: "/docs/Backend/EventSourcing/index.md",
    items: [
      { text: "总览：三种事件、两条路径与五个必失点", link: "/docs/Backend/EventSourcing/Overview/index.md" },
      { text: "事件存储：追加、顺序与并发", link: "/docs/Backend/EventSourcing/EventStore/index.md" },
      { text: "聚合重建与快照：把「从头」往后挪", link: "/docs/Backend/EventSourcing/Replay/index.md" },
      { text: "投影与读模型：位点、幂等与重建", link: "/docs/Backend/EventSourcing/Projection/index.md" },
      { text: "读写一致性：水位、滞后与读己之写", link: "/docs/Backend/EventSourcing/Consistency/index.md" },
      { text: "事件版本与兼容：只增不改的翻译链", link: "/docs/Backend/EventSourcing/Versioning/index.md" },
      { text: "实战：订单中心的事件时间线与三个读模型", link: "/docs/Backend/EventSourcing/Practice/index.md" },
      { text: "运维：分区、归档与重放演练", link: "/docs/Backend/EventSourcing/Ops/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/EventSourcing/FAQ/index.md" },
    ],
  },
];

export const ServiceMesh = [
  {
    text: "服务网格与东西向流量",
    link: "/docs/Backend/ServiceMesh/index.md",
    items: [
      { text: "概述：四个问题、三段链路与五档成熟度", link: "/docs/Backend/ServiceMesh/Overview/index.md" },
      { text: "架构形态：Sidecar、Ambient 与 xDS 下发", link: "/docs/Backend/ServiceMesh/Architecture/index.md" },
      { text: "身份与 mTLS：SPIFFE、证书轮换与授权策略", link: "/docs/Backend/ServiceMesh/Identity/index.md" },
      { text: "东西向流量治理：路由、灰度、超时与重试预算", link: "/docs/Backend/ServiceMesh/Traffic/index.md" },
      { text: "可观测性：指标基数、访问日志与链路", link: "/docs/Backend/ServiceMesh/Observability/index.md" },
      { text: "性能账本：每跳延迟、每 Pod 资源与节点密度", link: "/docs/Backend/ServiceMesh/Performance/index.md" },
      { text: "网格自身故障：控制面宕机、证书过期与升级事故", link: "/docs/Backend/ServiceMesh/Failure/index.md" },
      { text: "从 SDK 治理到网格：双栈迁移与回退", link: "/docs/Backend/ServiceMesh/Migration/index.md" },
      { text: "实战：本地集群跑通 mTLS、灰度与故障注入", link: "/docs/Backend/ServiceMesh/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ServiceMesh/FAQ/index.md" },
    ],
  },
];

export const MultiTenantSaaS = [
  {
    text: "多租户 SaaS 架构",
    link: "/docs/Backend/MultiTenantSaaS/index.md",
    items: [
      { text: "四个维度与五个必失点", link: "/docs/Backend/MultiTenantSaaS/Overview/index.md" },
      { text: "隔离三档：成本、体积与迁移路径", link: "/docs/Backend/MultiTenantSaaS/IsolationModel/index.md" },
      { text: "租户上下文：六段链与三个断点", link: "/docs/Backend/MultiTenantSaaS/TenantContext/index.md" },
      { text: "噪声邻居：公平排队的代价与收益", link: "/docs/Backend/MultiTenantSaaS/NoisyNeighbor/index.md" },
      { text: "配额执行：扣在哪一步决定超不超卖", link: "/docs/Backend/MultiTenantSaaS/QuotaEnforcement/index.md" },
      { text: "大租户与热点：倾斜、分片与单元化", link: "/docs/Backend/MultiTenantSaaS/HotTenant/index.md" },
      { text: "计量与账单：从事件到一行可解释的账", link: "/docs/Backend/MultiTenantSaaS/MeteringBilling/index.md" },
      { text: "生命周期：八个状态与一条没有入边的迁移", link: "/docs/Backend/MultiTenantSaaS/Lifecycle/index.md" },
      { text: "实战：一套可验收的多租户基线", link: "/docs/Backend/MultiTenantSaaS/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MultiTenantSaaS/FAQ/index.md" },
    ],
  },
];

export const RecommenderSystems = [
  {
    text: "推荐系统工程",
    link: "/docs/Backend/RecommenderSystems/index.md",
    items: [
      { text: "总览：一条推荐请求穿过的四段", link: "/docs/Backend/RecommenderSystems/Overview/index.md" },
      { text: "数据与样本：曝光日志怎么变成训练集", link: "/docs/Backend/RecommenderSystems/DataSamples/index.md" },
      { text: "召回：多路候选、ANN 损失与融合", link: "/docs/Backend/RecommenderSystems/Recall/index.md" },
      { text: "特征：训练与服务必须是同一个数", link: "/docs/Backend/RecommenderSystems/Features/index.md" },
      { text: "排序：AUC、校准与位置偏差", link: "/docs/Backend/RecommenderSystems/Ranking/index.md" },
      { text: "冷启动与探索：不探索就永远不知道", link: "/docs/Backend/RecommenderSystems/ColdStart/index.md" },
      { text: "在线服务：延迟预算、降级与兜底", link: "/docs/Backend/RecommenderSystems/Serving/index.md" },
      { text: "评估与实验：什么时候可以停", link: "/docs/Backend/RecommenderSystems/Evaluation/index.md" },
      { text: "实战：一个能跑起来的最小推荐服务", link: "/docs/Backend/RecommenderSystems/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/RecommenderSystems/FAQ/index.md" },
    ],
  },
];

export const MediaDelivery = [
  {
    text: "音视频交付工程",
    link: "/docs/Backend/MediaDelivery/index.md",
    items: [
      { text: "总览：五段链路与四条交接契约", link: "/docs/Backend/MediaDelivery/Overview/index.md" },
      { text: "入库：上传、校验与内容寻址", link: "/docs/Backend/MediaDelivery/Ingest/index.md" },
      { text: "转码：码率阶梯与按片定码率", link: "/docs/Backend/MediaDelivery/Transcoding/index.md" },
      { text: "封装：分片、GOP 对齐与清单", link: "/docs/Backend/MediaDelivery/Packaging/index.md" },
      { text: "分发：缓存键、回源率与预热", link: "/docs/Backend/MediaDelivery/Delivery/index.md" },
      { text: "播放：缓冲模型与 ABR 策略", link: "/docs/Backend/MediaDelivery/Playback/index.md" },
      { text: "体验与成本：指标分母与换算", link: "/docs/Backend/MediaDelivery/QoE/index.md" },
      { text: "保护：签名 URL、密钥与 DRM", link: "/docs/Backend/MediaDelivery/Protection/index.md" },
      { text: "实战：一条能跑起来的最小点播链路", link: "/docs/Backend/MediaDelivery/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MediaDelivery/FAQ/index.md" },
    ],
  },
];

export const RiskDecision = [
  {
    text: "实时风控决策",
    link: "/docs/Backend/RiskDecision/index.md",
    items: [
      { text: "总览：一条决策请求穿过的四段", link: "/docs/Backend/RiskDecision/Overview/index.md" },
      { text: "信号与特征：窗口、去重与时间旅行", link: "/docs/Backend/RiskDecision/Signals/index.md" },
      { text: "规则与决策表：优先级、互斥与灰度", link: "/docs/Backend/RiskDecision/Rules/index.md" },
      { text: "评分卡：WOE、刻度与校准", link: "/docs/Backend/RiskDecision/Scorecard/index.md" },
      { text: "案件与人工审核：队列、SLA 与回流", link: "/docs/Backend/RiskDecision/CaseReview/index.md" },
      { text: "度量与误杀治理：四个率与一条成本线", link: "/docs/Backend/RiskDecision/Metrics/index.md" },
      { text: "在线服务：预算、热更新与降级", link: "/docs/Backend/RiskDecision/Serving/index.md" },
      { text: "实战：一个能跑起来的最小决策服务", link: "/docs/Backend/RiskDecision/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/RiskDecision/FAQ/index.md" },
    ],
  },
];

export const PricingPromotion = [
  {
    text: "营销计价与优惠分摊",
    link: "/docs/Backend/PricingPromotion/index.md",
    items: [
      { text: "总览：从标价到应付的七段链", link: "/docs/Backend/PricingPromotion/Overview/index.md" },
      { text: "计价链路与三条不变式", link: "/docs/Backend/PricingPromotion/PriceChain/index.md" },
      { text: "优惠规则模型：作用域、互斥与优先级", link: "/docs/Backend/PricingPromotion/RuleModel/index.md" },
      { text: "最优券选择：组合空间、剪枝与贪心的误差", link: "/docs/Backend/PricingPromotion/BestCombination/index.md" },
      { text: "优惠分摊：最大余数法与逆向退款", link: "/docs/Backend/PricingPromotion/Allocation/index.md" },
      { text: "券库存与核销：超发、幂等与退券", link: "/docs/Backend/PricingPromotion/CouponStock/index.md" },
      { text: "试算与结算同源：快照、锁价与漂移", link: "/docs/Backend/PricingPromotion/Consistency/index.md" },
      { text: "实战：一个能跑起来的最小计价服务", link: "/docs/Backend/PricingPromotion/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/PricingPromotion/FAQ/index.md" },
    ],
  },
];

export const NotificationDelivery = [
  {
    text: "消息通知与触达工程",
    link: "/docs/Backend/NotificationDelivery/index.md",
    items: [
      { text: "总览：一条通知的七道闸", link: "/docs/Backend/NotificationDelivery/Overview/index.md" },
      { text: "通道矩阵：每组通道能保证什么、不能保证什么", link: "/docs/Backend/NotificationDelivery/Channels/index.md" },
      { text: "偏好中心：订阅、静默与退订的传播", link: "/docs/Backend/NotificationDelivery/Preferences/index.md" },
      { text: "模板与渲染：变量契约、缺失与版本", link: "/docs/Backend/NotificationDelivery/Templates/index.md" },
      { text: "频控与折叠：三种窗口算法与优先级", link: "/docs/Backend/NotificationDelivery/Throttling/index.md" },
      { text: "投递与回执：至少一次、去重与退信", link: "/docs/Backend/NotificationDelivery/Delivery/index.md" },
      { text: "收件箱读模型：未读数、游标与扩散方式", link: "/docs/Backend/NotificationDelivery/Inbox/index.md" },
      { text: "度量与止血：送达率的分母、告警与降级", link: "/docs/Backend/NotificationDelivery/Operations/index.md" },
      { text: "实战：一条能验收的最小触达链路", link: "/docs/Backend/NotificationDelivery/Practice/index.md" },
    ],
  },
];

export const SubscriptionBilling = [
  {
    text: "订阅计费与周期账单工程",
    link: "/docs/Backend/SubscriptionBilling/index.md",
    items: [
      { text: "总览：五段计费链与三个金额口径", link: "/docs/Backend/SubscriptionBilling/Overview/index.md" },
      { text: "定价模型与价格表：阶梯、席位与封顶", link: "/docs/Backend/SubscriptionBilling/Pricing/index.md" },
      { text: "周期与闭账：锚点、时区与迟到账", link: "/docs/Backend/SubscriptionBilling/Cycle/index.md" },
      { text: "升降配与折算：四种口径差多少", link: "/docs/Backend/SubscriptionBilling/Proration/index.md" },
      { text: "账单结构、税额口径与信用票据", link: "/docs/Backend/SubscriptionBilling/Invoice/index.md" },
      { text: "催收阶梯、账龄与服务降级", link: "/docs/Backend/SubscriptionBilling/Dunning/index.md" },
      { text: "三向对账与收入确认边界", link: "/docs/Backend/SubscriptionBilling/Reconciliation/index.md" },
      { text: "实战：一个能跑起来的最小订阅计费", link: "/docs/Backend/SubscriptionBilling/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/SubscriptionBilling/FAQ/index.md" },
    ],
  },
];

export const BulkDataExchange = [
  {
    text: "批量数据交换工程",
    link: "/docs/Backend/BulkDataExchange/index.md",
    items: [
      { text: "总览：七段交换链与三个成功定义", link: "/docs/Backend/BulkDataExchange/Overview/index.md" },
      { text: "文件契约：模板、列定义与版本", link: "/docs/Backend/BulkDataExchange/FileContract/index.md" },
      { text: "解析与编码：编码嗅探、引号与注入面", link: "/docs/Backend/BulkDataExchange/ParsingAndEncoding/index.md" },
      { text: "行级校验与错误回执", link: "/docs/Backend/BulkDataExchange/RowValidation/index.md" },
      { text: "幂等重跑、批次状态机与断点", link: "/docs/Backend/BulkDataExchange/IdempotentRerun/index.md" },
      { text: "导出：快照一致性、分页与流式下载", link: "/docs/Backend/BulkDataExchange/ExportSnapshot/index.md" },
      { text: "异步作业：进度、取消与并发", link: "/docs/Backend/BulkDataExchange/AsyncJob/index.md" },
      { text: "实战：一个能跑起来的最小交换链路", link: "/docs/Backend/BulkDataExchange/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/BulkDataExchange/FAQ/index.md" },
    ],
  },
];

export const SupportTicket = [
  {
    text: "客服工单与 SLA 履约工程",
    link: "/docs/Backend/SupportTicket/index.md",
    items: [
      { text: "总览：七段服务链与三个时间", link: "/docs/Backend/SupportTicket/Overview/index.md" },
      { text: "工单模型：六态、一会话与审计", link: "/docs/Backend/SupportTicket/TicketModel/index.md" },
      { text: "入口归并与重复合并", link: "/docs/Backend/SupportTicket/IntakeDedup/index.md" },
      { text: "分派与认领：技能、负载与抢占", link: "/docs/Backend/SupportTicket/Dispatch/index.md" },
      { text: "SLA 时钟：工作日历、暂停与夏令时", link: "/docs/Backend/SupportTicket/SLAClock/index.md" },
      { text: "升级与值班：阶梯、阈值与误升级", link: "/docs/Backend/SupportTicket/Escalation/index.md" },
      { text: "度量口径：四个分母陷阱", link: "/docs/Backend/SupportTicket/Metrics/index.md" },
      { text: "实战：一个能跑起来的最小履约链路", link: "/docs/Backend/SupportTicket/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/SupportTicket/FAQ/index.md" },
    ],
  },
];

export const ESignature = [
  {
    text: "电子签署与合同存证",
    link: "/docs/Backend/ESignature/index.md",
    items: [
      { text: "总览：七段链与四道闸门", link: "/docs/Backend/ESignature/Overview/index.md" },
      { text: "合同模型：模板、实例与版本快照", link: "/docs/Backend/ESignature/ContractModel/index.md" },
      { text: "会签流程：顺序、并行与状态机", link: "/docs/Backend/ESignature/SigningFlow/index.md" },
      { text: "字节范围与印章：签名到底签了什么", link: "/docs/Backend/ESignature/SealSignature/index.md" },
      { text: "实名与意愿：证明他是他且他同意", link: "/docs/Backend/ESignature/IdentityIntent/index.md" },
      { text: "证据链：哈希链、时间戳与外部锚定", link: "/docs/Backend/ESignature/EvidenceChain/index.md" },
      { text: "合规与留存：四要件与十五年", link: "/docs/Backend/ESignature/Compliance/index.md" },
      { text: "度量与验收：漏斗、时效与拒签", link: "/docs/Backend/ESignature/Metrics/index.md" },
      { text: "实战：一份合同走完签署与取证", link: "/docs/Backend/ESignature/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ESignature/FAQ/index.md" },
    ],
  },
];

export const ShippingCarrier = [
  {
    text: "履约交付与承运商集成工程",
    link: "/docs/Backend/ShippingCarrier/index.md",
    items: [
      { text: "总览：七段链与三个「发出去了」", link: "/docs/Backend/ShippingCarrier/Overview/index.md" },
      { text: "取号契约：幂等、号池与错误分类", link: "/docs/Backend/ShippingCarrier/LabelAPI/index.md" },
      { text: "面单渲染：模板、静区与打印留痕", link: "/docs/Backend/ShippingCarrier/LabelRender/index.md" },
      { text: "选渠道：地址、可达与运价", link: "/docs/Backend/ShippingCarrier/Sourcing/index.md" },
      { text: "轨迹归一：状态机、乱序与去重", link: "/docs/Backend/ShippingCarrier/Tracking/index.md" },
      { text: "异常件与承诺日：超时、丢失与赔付", link: "/docs/Backend/ShippingCarrier/ExceptionPromise/index.md" },
      { text: "承运商账单核对：计费重与差异归因", link: "/docs/Backend/ShippingCarrier/BillRecon/index.md" },
      { text: "实战：一单从取号到对账跑通七段", link: "/docs/Backend/ShippingCarrier/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ShippingCarrier/FAQ/index.md" },
    ],
  },
];

export const AdDelivery = [
  {
    text: "广告投放与实时竞价工程",
    link: "/docs/Backend/AdDelivery/index.md",
    items: [
      { text: "总览：七段投放链与三个口径", link: "/docs/Backend/AdDelivery/Overview/index.md" },
      { text: "供应链：SSP、DSP 与 ads.txt 三角", link: "/docs/Backend/AdDelivery/SupplyChain/index.md" },
      { text: "定向与频控：交集、四层窗口与隐私", link: "/docs/Backend/AdDelivery/Targeting/index.md" },
      { text: "竞价与排序：eCPM、一价二价与压价", link: "/docs/Backend/AdDelivery/Auction/index.md" },
      { text: "出价与计费：CPM、CPC 与 oCPM", link: "/docs/Backend/AdDelivery/Bidding/index.md" },
      { text: "预算与平滑：烧完、均匀与反馈", link: "/docs/Backend/AdDelivery/Pacing/index.md" },
      { text: "归因与回传：窗口、延迟与丢失", link: "/docs/Backend/AdDelivery/Attribution/index.md" },
      { text: "报表与对账：三套口径的差", link: "/docs/Backend/AdDelivery/Reporting/index.md" },
      { text: "实战：一条能跑起来的竞价链路", link: "/docs/Backend/AdDelivery/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/AdDelivery/FAQ/index.md" },
    ],
  },
];

export const GraphQL = [
  {
    text: "GraphQL 服务端工程",
    link: "/docs/Backend/GraphQL/index.md",
    items: [
      { text: "总览：一个端点、三个阶段与三个「打了几次库」", link: "/docs/Backend/GraphQL/Overview/index.md" },
      { text: "Schema 与 SDL：六类类型、四种修饰符与 null 冒泡", link: "/docs/Backend/GraphQL/Schema/index.md" },
      { text: "Query：字段解析、分页四法与 Connection 契约", link: "/docs/Backend/GraphQL/Query/index.md" },
      { text: "Mutation：串行、两通道与幂等键", link: "/docs/Backend/GraphQL/Mutation/index.md" },
      { text: "性能：N+1、DataLoader 与复杂度闸门", link: "/docs/Backend/GraphQL/Performance/index.md" },
      { text: "安全：三处鉴权、四个滥用面与内省开关", link: "/docs/Backend/GraphQL/Security/index.md" },
      { text: "实战：一套能跑起来的服务端骨架", link: "/docs/Backend/GraphQL/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/GraphQL/FAQ/index.md" },
      {
        text: "版本线（graphql-js 16 / 17）",
        collapsed: true,
        items: [
          { text: "16 线（维护中）：Apollo Server 5 的唯一可行基线", link: "/docs/Backend/GraphQL/Graphql16/index.md" },
          { text: "17 线（当前主线）：Node 22+ 与六个被删的导出", link: "/docs/Backend/GraphQL/Graphql17/index.md" },
        ],
      },
    ],
  },
];

export const LoyaltyProgram = [
  {
    text: "会员积分与储值账户工程",
    link: "/docs/Backend/LoyaltyProgram/index.md",
    items: [
      { text: "总览：七段权益链与三本账", link: "/docs/Backend/LoyaltyProgram/Overview/index.md" },
      { text: "账户与流水：批次、余额与不变式", link: "/docs/Backend/LoyaltyProgram/AccountModel/index.md" },
      { text: "获取与冲正：规则、上限与幂等入账", link: "/docs/Backend/LoyaltyProgram/EarnRules/index.md" },
      { text: "抵扣与结算：换算、封顶与部分退款", link: "/docs/Backend/LoyaltyProgram/RedeemSettle/index.md" },
      { text: "过期与失效：批次、顺序与宽限", link: "/docs/Backend/LoyaltyProgram/ExpiryBatch/index.md" },
      { text: "储值账户：本金、赠送金与退卡", link: "/docs/Backend/LoyaltyProgram/StoredValue/index.md" },
      { text: "等级与权益：成长值、升降级与发放幂等", link: "/docs/Backend/LoyaltyProgram/TierBenefit/index.md" },
      { text: "负债与对账：breakage、合同负债与三方核对", link: "/docs/Backend/LoyaltyProgram/LiabilityRecon/index.md" },
      { text: "实战：一套能跑起来的最小账户链路", link: "/docs/Backend/LoyaltyProgram/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/LoyaltyProgram/FAQ/index.md" },
    ],
  },
];

export const OpenPlatform = [
  {
    text: "开放平台与 API 产品化工程",
    link: "/docs/Backend/OpenPlatform/index.md",
    items: [
      { text: "总览：七段链与四条边界", link: "/docs/Backend/OpenPlatform/Overview/index.md" },
      { text: "应用与凭证签名：密钥、签名串与防重放", link: "/docs/Backend/OpenPlatform/AppCredential/index.md" },
      { text: "授权与令牌：四种模式、scope 与撤销", link: "/docs/Backend/OpenPlatform/GrantToken/index.md" },
      { text: "配额、限流与用量：三个数怎么一致", link: "/docs/Backend/OpenPlatform/QuotaUsage/index.md" },
      { text: "事件订阅与重投：outbox、退避与死信", link: "/docs/Backend/OpenPlatform/EventWebhook/index.md" },
      { text: "版本与弃用：公告、Sunset 与下线判据", link: "/docs/Backend/OpenPlatform/VersionLifecycle/index.md" },
      { text: "实战：一套能跑起来的最小开放平台", link: "/docs/Backend/OpenPlatform/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/OpenPlatform/FAQ/index.md" },
    ],
  },
];

export const IoTDevice = [
  {
    text: "物联网设备接入与指令下发工程",
    link: "/docs/Backend/IoTDevice/index.md",
    items: [
      { text: "总览：七段链与三个「在线」", link: "/docs/Backend/IoTDevice/Overview/index.md" },
      { text: "设备身份与凭证：三元组、烧录与轮换", link: "/docs/Backend/IoTDevice/DeviceIdentity/index.md" },
      { text: "连接与会话：KeepAlive、遗嘱与抢占", link: "/docs/Backend/IoTDevice/ConnectionSession/index.md" },
      { text: "设备影子：期望态、报告态与版本号", link: "/docs/Backend/IoTDevice/DeviceShadow/index.md" },
      { text: "指令下发：幂等键、超时与离线队列", link: "/docs/Backend/IoTDevice/CommandDispatch/index.md" },
      { text: "固件升级：签名、灰度与 A/B 回滚", link: "/docs/Backend/IoTDevice/FirmwareOTA/index.md" },
      { text: "遥测接入：设备时钟、去重与降采样", link: "/docs/Backend/IoTDevice/TelemetryIngest/index.md" },
      { text: "实战：本机跑通一条闭环", link: "/docs/Backend/IoTDevice/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/IoTDevice/FAQ/index.md" },
    ],
  },
];

export const ProcureToPay = [
  {
    text: "采购到付款（P2P）与三单匹配工程",
    link: "/docs/Backend/ProcureToPay/index.md",
    items: [
      { text: "总览：七段链与四个时点", link: "/docs/Backend/ProcureToPay/Overview/index.md" },
      { text: "需求申请与预算占用", link: "/docs/Backend/ProcureToPay/Requisition/index.md" },
      { text: "寻源、密封报价与供应商准入", link: "/docs/Backend/ProcureToPay/Sourcing/index.md" },
      { text: "采购订单与变更", link: "/docs/Backend/ProcureToPay/PurchaseOrder/index.md" },
      { text: "收货、质检与暂估", link: "/docs/Backend/ProcureToPay/GoodsReceipt/index.md" },
      { text: "三单匹配与容差", link: "/docs/Backend/ProcureToPay/InvoiceMatch/index.md" },
      { text: "付款排程与折扣", link: "/docs/Backend/ProcureToPay/PaymentRun/index.md" },
      { text: "实战：本机跑通一条闭环", link: "/docs/Backend/ProcureToPay/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ProcureToPay/FAQ/index.md" },
    ],
  },
];

export const SupplierCollaboration = [
  {
    text: "供应商协同与价格主数据工程",
    link: "/docs/Backend/SupplierCollaboration/index.md",
    items: [
      { text: "总览：六段协同链与三个「价格」", link: "/docs/Backend/SupplierCollaboration/Overview/index.md" },
      { text: "供应商门户与可见范围", link: "/docs/Backend/SupplierCollaboration/SupplierPortal/index.md" },
      { text: "价格协议与阶梯价", link: "/docs/Backend/SupplierCollaboration/PriceAgreement/index.md" },
      { text: "料号、单位与价格主数据", link: "/docs/Backend/SupplierCollaboration/PriceMaster/index.md" },
      { text: "VMI 与寄售", link: "/docs/Backend/SupplierCollaboration/VmiConsignment/index.md" },
      { text: "三单匹配的批量复核", link: "/docs/Backend/SupplierCollaboration/BatchReview/index.md" },
      { text: "供应商对账日报", link: "/docs/Backend/SupplierCollaboration/ReconciliationDaily/index.md" },
      { text: "实战：本机跑通一条协同闭环", link: "/docs/Backend/SupplierCollaboration/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/SupplierCollaboration/FAQ/index.md" },
    ],
  },
];

export const RevenueRecognition = [
  {
    text: "收入确认与递延收入工程",
    link: "/docs/Backend/RevenueRecognition/index.md",
    items: [
      { text: "总览：五段确认链与五个「收入」", link: "/docs/Backend/RevenueRecognition/Overview/index.md" },
      { text: "五步法的工程落点", link: "/docs/Backend/RevenueRecognition/FiveStep/index.md" },
      { text: "时段与时点：走哪条路", link: "/docs/Backend/RevenueRecognition/Timing/index.md" },
      { text: "合同资产、合同负债与应收", link: "/docs/Backend/RevenueRecognition/ContractBalance/index.md" },
      { text: "可变对价与退款负债", link: "/docs/Backend/RevenueRecognition/VariableConsideration/index.md" },
      { text: "合同变更与退款", link: "/docs/Backend/RevenueRecognition/Modification/index.md" },
      { text: "交易价格的分摊", link: "/docs/Backend/RevenueRecognition/Allocation/index.md" },
      { text: "披露口径与月结", link: "/docs/Backend/RevenueRecognition/Disclosure/index.md" },
      { text: "实战：本机跑通一条确认闭环", link: "/docs/Backend/RevenueRecognition/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/RevenueRecognition/FAQ/index.md" },
    ],
  },
];

export const MultiCurrency = [
  {
    text: "多币种与汇率折算工程",
    link: "/docs/Backend/MultiCurrency/index.md",
    items: [
      { text: "总览：七段折算链与四种币种", link: "/docs/Backend/MultiCurrency/Overview/index.md" },
      { text: "金额与最小单位", link: "/docs/Backend/MultiCurrency/MoneyModel/index.md" },
      { text: "汇率来源与快照", link: "/docs/Backend/MultiCurrency/RateSource/index.md" },
      { text: "换算路径", link: "/docs/Backend/MultiCurrency/Conversion/index.md" },
      { text: "取整与分摊", link: "/docs/Backend/MultiCurrency/Rounding/index.md" },
      { text: "期末重估", link: "/docs/Backend/MultiCurrency/Valuation/index.md" },
      { text: "结算与已实现损益", link: "/docs/Backend/MultiCurrency/Settlement/index.md" },
      { text: "多币种对账与报表折算", link: "/docs/Backend/MultiCurrency/Reconciliation/index.md" },
      { text: "实战：本机跑通一条折算闭环", link: "/docs/Backend/MultiCurrency/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MultiCurrency/FAQ/index.md" },
    ],
  },
];

export const FixedAsset = [
  {
    text: "资产台账与折旧摊销工程",
    link: "/docs/Backend/FixedAsset/index.md",
    items: [
      { text: "总览：七段资产链与三个「在账上」", link: "/docs/Backend/FixedAsset/Overview/index.md" },
      { text: "资产卡片与组件拆分", link: "/docs/Backend/FixedAsset/AssetCard/index.md" },
      { text: "取得成本与资本化边界", link: "/docs/Backend/FixedAsset/Capitalization/index.md" },
      { text: "折旧方法与月度引擎", link: "/docs/Backend/FixedAsset/Depreciation/index.md" },
      { text: "变更：转移、改良、减值", link: "/docs/Backend/FixedAsset/Movement/index.md" },
      { text: "处置与清理", link: "/docs/Backend/FixedAsset/Disposal/index.md" },
      { text: "资产盘点与账实核对", link: "/docs/Backend/FixedAsset/Inventory/index.md" },
      { text: "与总账的勾稽与月结", link: "/docs/Backend/FixedAsset/Ledger/index.md" },
      { text: "实战：从建卡到处置的可运行闭环", link: "/docs/Backend/FixedAsset/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/FixedAsset/FAQ/index.md" },
    ],
  },
];

export const CostAccounting = [
  {
    text: "成本核算与月末结账工程",
    link: "/docs/Backend/CostAccounting/index.md",
    items: [
      { text: "总览：七段成本链与三条守恒式", link: "/docs/Backend/CostAccounting/Overview/index.md" },
      { text: "成本对象与归集维度", link: "/docs/Backend/CostAccounting/CostObject/index.md" },
      { text: "存货计价与出库成本", link: "/docs/Backend/CostAccounting/InventoryCosting/index.md" },
      { text: "辅助生产与分摊", link: "/docs/Backend/CostAccounting/Allocation/index.md" },
      { text: "标准成本与差异分析", link: "/docs/Backend/CostAccounting/StandardCost/index.md" },
      { text: "月末结账的顺序与幂等", link: "/docs/Backend/CostAccounting/MonthEndClose/index.md" },
      { text: "在制品、约当产量与联产品", link: "/docs/Backend/CostAccounting/WipYield/index.md" },
      { text: "三方勾稽：台账、明细与总账", link: "/docs/Backend/CostAccounting/Reconciliation/index.md" },
      { text: "实战：一个月成本核算的全流程", link: "/docs/Backend/CostAccounting/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/CostAccounting/FAQ/index.md" },
    ],
  },
];

export const Payroll = [
  {
    text: "薪酬核算与个税社保工程",
    link: "/docs/Backend/Payroll/index.md",
    items: [
      { text: "总览：七段薪酬链与三个「发多少」", link: "/docs/Backend/Payroll/Overview/index.md" },
      { text: "应发、扣款与计薪天数", link: "/docs/Backend/Payroll/GrossToNet/index.md" },
      { text: "个税累计预扣与年度重置", link: "/docs/Backend/Payroll/IIT/index.md" },
      { text: "社保公积金基数与比例", link: "/docs/Backend/Payroll/SocialInsurance/index.md" },
      { text: "补发、追溯与跨期归属", link: "/docs/Backend/Payroll/RetroPay/index.md" },
      { text: "离职结算与年终奖", link: "/docs/Backend/Payroll/Settlement/index.md" },
      { text: "银行代发、工资条与可见范围", link: "/docs/Backend/Payroll/Payout/index.md" },
      { text: "成本归集与总账勾稽", link: "/docs/Backend/Payroll/Ledger/index.md" },
      { text: "实战：从考勤到入账的可运行闭环", link: "/docs/Backend/Payroll/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/Payroll/FAQ/index.md" },
    ],
  },
];

export const Treasury = [
  {
    text: "资金管理与现金流预测",
    link: "/docs/Backend/Treasury/index.md",
    items: [
      { text: "总览：七段资金链与三个「有多少钱」", link: "/docs/Backend/Treasury/Overview/index.md" },
      { text: "账户、余额与价值日期", link: "/docs/Backend/Treasury/AccountModel/index.md" },
      { text: "收款认领与未认领池", link: "/docs/Backend/Treasury/Inflow/index.md" },
      { text: "付款工厂与账号白名单", link: "/docs/Backend/Treasury/Outflow/index.md" },
      { text: "头寸、多银行与资金归集", link: "/docs/Backend/Treasury/Positioning/index.md" },
      { text: "13 周滚动预测与现金缺口", link: "/docs/Backend/Treasury/Forecast/index.md" },
      { text: "银行对账与对账单解析", link: "/docs/Backend/Treasury/Statement/index.md" },
      { text: "短期融资、额度与计息基准", link: "/docs/Backend/Treasury/Funding/index.md" },
      { text: "实战：从到账到调节表的闭环", link: "/docs/Backend/Treasury/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/Treasury/FAQ/index.md" },
    ],
  },
];

export const Manufacturing = [
  {
    text: "生产执行与工单报工",
    link: "/docs/Backend/Manufacturing/index.md",
    items: [
      { text: "总览：七段链与三个「做完了」", link: "/docs/Backend/Manufacturing/Overview/index.md" },
      { text: "排产、有限产能与交期承诺", link: "/docs/Backend/Manufacturing/Planning/index.md" },
      { text: "工单模型、状态机与变更", link: "/docs/Backend/Manufacturing/OrderModel/index.md" },
      { text: "工艺路线、工作中心与标准工时", link: "/docs/Backend/Manufacturing/Routing/index.md" },
      { text: "备料、领退料与倒冲", link: "/docs/Backend/Manufacturing/MaterialIssue/index.md" },
      { text: "报工、在制品与工序交接", link: "/docs/Backend/Manufacturing/Reporting/index.md" },
      { text: "过程质检、返工与让步接收", link: "/docs/Backend/Manufacturing/Quality/index.md" },
      { text: "完工入库、批次与追溯", link: "/docs/Backend/Manufacturing/Completion/index.md" },
      { text: "实战：从排产到入库的可运行闭环", link: "/docs/Backend/Manufacturing/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/Manufacturing/FAQ/index.md" },
    ],
  },
];

export const EquipmentMaintenance = [
  {
    text: "设备维护与可靠性",
    link: "/docs/Backend/EquipmentMaintenance/index.md",
    items: [
      { text: "总览：七段链与三个「好了」", link: "/docs/Backend/EquipmentMaintenance/Overview/index.md" },
      { text: "设备台账、功能位置与关键性分级", link: "/docs/Backend/EquipmentMaintenance/AssetRegister/index.md" },
      { text: "维护策略与间隔：BM / PM / CBM / PdM", link: "/docs/Backend/EquipmentMaintenance/Strategy/index.md" },
      { text: "点检、状态监测与阈值", link: "/docs/Backend/EquipmentMaintenance/Inspection/index.md" },
      { text: "报修、工单状态机与停机登记", link: "/docs/Backend/EquipmentMaintenance/WorkOrder/index.md" },
      { text: "备件、可修复件与安全库存", link: "/docs/Backend/EquipmentMaintenance/SpareParts/index.md" },
      { text: "停机口径、可用率与 OEE 分解", link: "/docs/Backend/EquipmentMaintenance/Downtime/index.md" },
      { text: "可靠性：MTBF、Weibull 与冗余", link: "/docs/Backend/EquipmentMaintenance/Reliability/index.md" },
      { text: "实战：从台账到可复算可用率的闭环", link: "/docs/Backend/EquipmentMaintenance/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/EquipmentMaintenance/FAQ/index.md" },
    ],
  },
];

export const Consolidation = [
  {
    text: "合并报表与内部抵销",
    link: "/docs/Backend/Consolidation/index.md",
    items: [
      { text: "总览：七段链与三个「合并数」", link: "/docs/Backend/Consolidation/Overview/index.md" },
      { text: "合并范围、控制与有效持股", link: "/docs/Backend/Consolidation/GroupStructure/index.md" },
      { text: "报表包、科目映射与关账", link: "/docs/Backend/Consolidation/ReportingPackage/index.md" },
      { text: "内部交易识别与往来对账", link: "/docs/Backend/Consolidation/Intercompany/index.md" },
      { text: "抵销分录引擎与抵销台账", link: "/docs/Backend/Consolidation/Elimination/index.md" },
      { text: "外币报表折算与 CTA", link: "/docs/Backend/Consolidation/Translation/index.md" },
      { text: "少数股东权益与超额亏损", link: "/docs/Backend/Consolidation/Minority/index.md" },
      { text: "合并试算、三道勾稽与出表", link: "/docs/Backend/Consolidation/ConsolidatedTrial/index.md" },
      { text: "实战：10 张表跑通一个月的合并", link: "/docs/Backend/Consolidation/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/Consolidation/FAQ/index.md" },
    ],
  },
];

export const CustomerIdentity = [
  {
    text: "客户身份归并与主数据",
    link: "/docs/Backend/CustomerIdentity/index.md",
    items: [
      { text: "总览：七段链与三个「同一个人」", link: "/docs/Backend/CustomerIdentity/Overview/index.md" },
      { text: "记录模型：三层结构与四类归一化", link: "/docs/Backend/CustomerIdentity/RecordModel/index.md" },
      { text: "分块与候选对：把平方级压成线性级", link: "/docs/Backend/CustomerIdentity/Blocking/index.md" },
      { text: "匹配规则与打分：阈值是钱的选择", link: "/docs/Backend/CustomerIdentity/Matching/index.md" },
      { text: "成簇与传递闭包：三对都对，簇可能全错", link: "/docs/Backend/CustomerIdentity/Clustering/index.md" },
      { text: "金记录：每个字段各自存活", link: "/docs/Backend/CustomerIdentity/GoldenRecord/index.md" },
      { text: "合并与别名：一扇门和一串门牌", link: "/docs/Backend/CustomerIdentity/MergeAlias/index.md" },
      { text: "同意、可见范围与删除", link: "/docs/Backend/CustomerIdentity/Privacy/index.md" },
      { text: "度量与验收：四个率与一条成本线", link: "/docs/Backend/CustomerIdentity/Metrics/index.md" },
      { text: "实战：七张表跑通一次归并", link: "/docs/Backend/CustomerIdentity/Practice/index.md" },
    ],
  },
];

// 全面预算与经营分析
export const Budgeting = [
  {
    text: "全面预算与经营分析",
    link: "/docs/Backend/Budgeting/index.md",
    items: [
      { text: "总览：七段链与三个「预算」", link: "/docs/Backend/Budgeting/Overview/index.md" },
      { text: "编制与基线：三轮收敛怎么收", link: "/docs/Backend/Budgeting/PlanningCycle/index.md" },
      { text: "责任中心与矩阵归属", link: "/docs/Backend/Budgeting/ResponsibilityModel/index.md" },
      { text: "审批与版本：版本是单向的", link: "/docs/Backend/Budgeting/ApprovalVersion/index.md" },
      { text: "期间化、承诺与预算控制", link: "/docs/Backend/Budgeting/PeriodCommitment/index.md" },
      { text: "差异归因与口径桥", link: "/docs/Backend/Budgeting/Variance/index.md" },
      { text: "滚动预测：三轨并行与偏差方向", link: "/docs/Backend/Budgeting/Forecast/index.md" },
      { text: "分摊与内部转移定价", link: "/docs/Backend/Budgeting/Allocation/index.md" },
      { text: "度量与验收：执行率的分母", link: "/docs/Backend/Budgeting/Metrics/index.md" },
      { text: "实战：九张表跑通一次额度控制", link: "/docs/Backend/Budgeting/Practice/index.md" },
    ],
  },
];

// 碳排放核算与 ESG 披露工程
export const CarbonAccounting = [
  {
    text: "碳排放核算与 ESG 披露",
    link: "/docs/Backend/CarbonAccounting/index.md",
    items: [
      { text: "总览：七段链与三个「碳」", link: "/docs/Backend/CarbonAccounting/Overview/index.md" },
      { text: "组织边界与合并方法", link: "/docs/Backend/CarbonAccounting/BoundaryOrg/index.md" },
      { text: "活动数据：来源、期间与缺失", link: "/docs/Backend/CarbonAccounting/ActivityData/index.md" },
      { text: "排放因子与 GWP：两个版本维度", link: "/docs/Backend/CarbonAccounting/EmissionFactor/index.md" },
      { text: "范围二双报：位置法与市场法", link: "/docs/Backend/CarbonAccounting/Scope2Dual/index.md" },
      { text: "范围三：十五类与两种算法", link: "/docs/Backend/CarbonAccounting/Scope3/index.md" },
      { text: "分配与产品碳足迹", link: "/docs/Backend/CarbonAccounting/Allocation/index.md" },
      { text: "数据质量、不确定性与重大性", link: "/docs/Backend/CarbonAccounting/Uncertainty/index.md" },
      { text: "披露、重述与履约", link: "/docs/Backend/CarbonAccounting/Disclosure/index.md" },
      { text: "实战：八张表跑通一次核算", link: "/docs/Backend/CarbonAccounting/Practice/index.md" },
    ],
  },
];

// 组织与任职异动工程
export const OrgPeople = [
  {
    text: "组织与任职异动工程",
    link: "/docs/Backend/OrgPeople/index.md",
    items: [
      { text: "总览：七段链与三个「在哪个部门」", link: "/docs/Backend/OrgPeople/Overview/index.md" },
      { text: "组织单元：三种存法与搬迁代价", link: "/docs/Backend/OrgPeople/OrgModel/index.md" },
      { text: "岗位与编制：占编的四种口径", link: "/docs/Backend/OrgPeople/Position/index.md" },
      { text: "任职与生效日期：双时态怎么写", link: "/docs/Backend/OrgPeople/Employment/index.md" },
      { text: "异动：一次原子替换，不是两次更新", link: "/docs/Backend/OrgPeople/Transfer/index.md" },
      { text: "汇报线：实线、虚线与环", link: "/docs/Backend/OrgPeople/ReportingLine/index.md" },
      { text: "成本归属：按天分摊与整月归属", link: "/docs/Backend/OrgPeople/CostAllocation/index.md" },
      { text: "时点查询与快照：索引、快照与重建", link: "/docs/Backend/OrgPeople/TimeTravel/index.md" },
      { text: "度量与数据质量：四个指标四个分母", link: "/docs/Backend/OrgPeople/Metrics/index.md" },
      { text: "实战：七张表、三个触发器、九条断言", link: "/docs/Backend/OrgPeople/Practice/index.md" },
    ],
  },
];

// 理赔作业与赔付计算工程
export const ClaimsProcessing = [
  {
    text: "理赔作业与赔付计算工程",
    link: "/docs/Backend/ClaimsProcessing/index.md",
    items: [
      { text: "总览：七段链与三个「赔多少」", link: "/docs/Backend/ClaimsProcessing/Overview/index.md" },
      { text: "案件模型与状态机：八态九迁移", link: "/docs/Backend/ClaimsProcessing/ClaimModel/index.md" },
      { text: "报案受理与归并：事故指纹怎么写", link: "/docs/Backend/ClaimsProcessing/Intake/index.md" },
      { text: "条款与责任判定：四问与四口径", link: "/docs/Backend/ClaimsProcessing/Coverage/index.md" },
      { text: "查勘定损与明细核定", link: "/docs/Backend/ClaimsProcessing/Assessment/index.md" },
      { text: "赔付、支付与追偿", link: "/docs/Backend/ClaimsProcessing/Payment/index.md" },
      { text: "准备金与 IBNR：三角怎么读", link: "/docs/Backend/ClaimsProcessing/Reserve/index.md" },
      { text: "度量与反欺诈：四个分母", link: "/docs/Backend/ClaimsProcessing/Metrics/index.md" },
      { text: "实战：九张表、三个触发器、十一条断言", link: "/docs/Backend/ClaimsProcessing/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ClaimsProcessing/FAQ/index.md" },
    ],
  },
];

// 培训与资质认证工程
export const TrainingQualification = [
  {
    text: "培训与资质认证工程",
    link: "/docs/Backend/TrainingQualification/index.md",
    items: [
      { text: "总览：七段链与三个「会了」", link: "/docs/Backend/TrainingQualification/Overview/index.md" },
      { text: "岗位资质矩阵：谁该会什么", link: "/docs/Backend/TrainingQualification/Matrix/index.md" },
      { text: "排期、报名与学时：三个口径", link: "/docs/Backend/TrainingQualification/Delivery/index.md" },
      { text: "考核与题库：及格线是一道测量题", link: "/docs/Backend/TrainingQualification/Assessment/index.md" },
      { text: "证书与有效期：四种结局", link: "/docs/Backend/TrainingQualification/Certificate/index.md" },
      { text: "上岗准入：判定点在哪里", link: "/docs/Backend/TrainingQualification/AccessGate/index.md" },
      { text: "到期与复训：波峰与提前期", link: "/docs/Backend/TrainingQualification/Recert/index.md" },
      { text: "度量与合规报表：四个分母", link: "/docs/Backend/TrainingQualification/Metrics/index.md" },
      { text: "实战：八张表、三个触发器、九条断言", link: "/docs/Backend/TrainingQualification/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/TrainingQualification/FAQ/index.md" },
    ],
  },
];

// 费用报销与差旅费控工程
export const ExpenseReimbursement = [
  {
    text: "费用报销与差旅费控工程",
    link: "/docs/Backend/ExpenseReimbursement/index.md",
    items: [
      { text: "总览：七段链与三个「报了多少钱」", link: "/docs/Backend/ExpenseReimbursement/Overview/index.md" },
      { text: "制度与差标：一张表背后的四层", link: "/docs/Backend/ExpenseReimbursement/Policy/index.md" },
      { text: "单据模型：八态、三层与九条迁移", link: "/docs/Backend/ExpenseReimbursement/ClaimModel/index.md" },
      { text: "票据与查验：一张票的五个属性", link: "/docs/Backend/ExpenseReimbursement/Receipt/index.md" },
      { text: "审批路由：阈值、矩阵与自审", link: "/docs/Backend/ExpenseReimbursement/Approval/index.md" },
      { text: "借款与核销：余额对了账龄可能全错", link: "/docs/Backend/ExpenseReimbursement/Advance/index.md" },
      { text: "支付与代付：五个必须对上的东西", link: "/docs/Backend/ExpenseReimbursement/Payment/index.md" },
      { text: "成本归属与期间：三个日期，三种归属", link: "/docs/Backend/ExpenseReimbursement/Allocation/index.md" },
      { text: "稽查与合规：抽样、异常与税前扣除", link: "/docs/Backend/ExpenseReimbursement/Audit/index.md" },
      { text: "实战：七张表、三个触发器、九条断言", link: "/docs/Backend/ExpenseReimbursement/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ExpenseReimbursement/FAQ/index.md" },
    ],
  },
];


// 考勤排班与工时核算工程
export const TimeAttendance = [
  {
    text: "考勤排班与工时核算工程",
    link: "/docs/Backend/TimeAttendance/Overview/index.md",
    items: [
      { text: "总览：七段链与三个「出勤」", link: "/docs/Backend/TimeAttendance/Overview/index.md" },
    ],
  },
];

// 指标平台与语义层工程
export const MetricPlatform = [
  {
    text: "指标平台与语义层工程",
    link: "/docs/Backend/MetricPlatform/index.md",
    items: [
      { text: "总览：七段链与三个「同一个数」", link: "/docs/Backend/MetricPlatform/Overview/index.md" },
      { text: "指标定义与口径契约", link: "/docs/Backend/MetricPlatform/Definition/index.md" },
      { text: "版本、生效期与回溯", link: "/docs/Backend/MetricPlatform/Version/index.md" },
      { text: "语义层与查询编译", link: "/docs/Backend/MetricPlatform/Compile/index.md" },
      { text: "预聚合、物化与可加性", link: "/docs/Backend/MetricPlatform/Aggregate/index.md" },
      { text: "血缘与影响面", link: "/docs/Backend/MetricPlatform/Lineage/index.md" },
      { text: "权限、行级过滤与脱敏", link: "/docs/Backend/MetricPlatform/Access/index.md" },
      { text: "双口径对账与差异归因", link: "/docs/Backend/MetricPlatform/Reconcile/index.md" },
      { text: "实战：七张表、四个触发器、九条断言", link: "/docs/Backend/MetricPlatform/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MetricPlatform/FAQ/index.md" },
    ],
  },
];

// 门店零售与 POS 收银工程
export const RetailPOS = [
  {
    text: "门店零售与 POS 收银工程",
    link: "/docs/Backend/RetailPOS/index.md",
    items: [
      { text: "总览：七段链与三个「收了多少钱」", link: "/docs/Backend/RetailPOS/Overview/index.md" },
      { text: "班次与钱箱：备用金、缴款与长短款", link: "/docs/Backend/RetailPOS/ShiftDrawer/index.md" },
      { text: "价目下发：版本、生效时点与离线缓存", link: "/docs/Backend/RetailPOS/PriceSync/index.md" },
      { text: "点单与挂单：票、行、锁", link: "/docs/Backend/RetailPOS/Basket/index.md" },
      { text: "优惠与凑整：顺序、分摊与余数", link: "/docs/Backend/RetailPOS/PromotionStack/index.md" },
      { text: "支付与找零：组合支付、冲正与结算", link: "/docs/Backend/RetailPOS/PaymentTender/index.md" },
      { text: "退货与冲红：原单匹配与部分退额度", link: "/docs/Backend/RetailPOS/ReturnRefund/index.md" },
      { text: "离线补传：本地队列、票号与幂等", link: "/docs/Backend/RetailPOS/OfflineSync/index.md" },
      { text: "班结与日结：三口径对账与差异归因", link: "/docs/Backend/RetailPOS/DayClose/index.md" },
      { text: "实战：八张表、三个触发器、十三条断言", link: "/docs/Backend/RetailPOS/Practice/index.md" },
    ],
  },
];

// 临床试验数据管理与盲态工程
export const ClinicalTrial = [
  {
    text: "临床试验数据管理与盲态工程",
    link: "/docs/Backend/ClinicalTrial/index.md",
    items: [
      { text: "总览：七段链与三个「这份数据可不可信」", link: "/docs/Backend/ClinicalTrial/Overview/index.md" },
      { text: "方案到建库：字段、编码表与核查规则", link: "/docs/Backend/ClinicalTrial/ProtocolBuild/index.md" },
      { text: "入排与筛选：窗期、编号与筛败记录", link: "/docs/Backend/ClinicalTrial/Eligibility/index.md" },
      { text: "随机化与发药：区组、分层与分配隐藏", link: "/docs/Backend/ClinicalTrial/Randomization/index.md" },
      { text: "双人录入与质疑：DDE、SDV 与闭环", link: "/docs/Backend/ClinicalTrial/DataEntry/index.md" },
      { text: "逻辑核查与单位：规则设计与噪音比", link: "/docs/Backend/ClinicalTrial/EditCheck/index.md" },
      { text: "安全性事件与编码：AE、SAE 与 MedDRA", link: "/docs/Backend/ClinicalTrial/Safety/index.md" },
      { text: "盲态与揭盲：四道闸与破盲处置", link: "/docs/Backend/ClinicalTrial/BlindMaintenance/index.md" },
      { text: "偏离、锁库与留痕：三个分析集与 Part 11", link: "/docs/Backend/ClinicalTrial/LockAudit/index.md" },
      { text: "实战：八张表、四个触发器、十三条断言", link: "/docs/Backend/ClinicalTrial/Practice/index.md" },
    ],
  },
];

// 预约与资源档期工程
export const AppointmentBooking = [
  {
    text: "预约与资源档期工程",
    link: "/docs/Backend/AppointmentBooking/index.md",
    items: [
      { text: "总览：七段链与三个「还有没有位置」", link: "/docs/Backend/AppointmentBooking/Overview/index.md" },
      { text: "档期与时段建模：容量五减项与半开区间", link: "/docs/Backend/AppointmentBooking/SlotModel/index.md" },
      { text: "开档与放号：配额、节奏与预放撤回", link: "/docs/Backend/AppointmentBooking/Release/index.md" },
      { text: "占量与并发：先查后改、条件更新与唯一键", link: "/docs/Backend/AppointmentBooking/Concurrency/index.md" },
      { text: "占位与支付：六态五边、到期释放与回调乱序", link: "/docs/Backend/AppointmentBooking/Hold/index.md" },
      { text: "改期与取消：两动作守恒与违约金阶梯", link: "/docs/Backend/AppointmentBooking/Reschedule/index.md" },
      { text: "履约与核销：幂等写、爽约判定与超售临界", link: "/docs/Backend/AppointmentBooking/Checkin/index.md" },
      { text: "候补与递补：通知几人、窗口多长、顺延几次", link: "/docs/Backend/AppointmentBooking/Waitlist/index.md" },
      { text: "渠道同步与对账：四种差异形状与三口径", link: "/docs/Backend/AppointmentBooking/Reconcile/index.md" },
      { text: "实战：九张表、四个触发器、十三条断言", link: "/docs/Backend/AppointmentBooking/Practice/index.md" },
    ],
  },
];

// 承保与保单管理工程
export const UnderwritingPolicy = [
  {
    text: "承保与保单管理工程",
    link: "/docs/Backend/UnderwritingPolicy/index.md",
    items: [
      { text: "总览：七段链与四个「多少」", link: "/docs/Backend/UnderwritingPolicy/Overview/index.md" },
      { text: "产品与条款建模：版本、险种与保额档位", link: "/docs/Backend/UnderwritingPolicy/ProductModel/index.md" },
      { text: "投保与告知：三角色、可保利益与不可改", link: "/docs/Backend/UnderwritingPolicy/Application/index.md" },
      { text: "核保：五结局、规则顺序与转人工", link: "/docs/Backend/UnderwritingPolicy/Underwriting/index.md" },
      { text: "费率与计价：因子相乘与五步取整", link: "/docs/Backend/UnderwritingPolicy/Rating/index.md" },
      { text: "出单：四个日期、保单号与已赚", link: "/docs/Backend/UnderwritingPolicy/PolicyIssue/index.md" },
      { text: "批改：八类批单、加退费与序号连续", link: "/docs/Backend/UnderwritingPolicy/Endorsement/index.md" },
      { text: "续保与退保：NCD、宽限期与短期费率", link: "/docs/Backend/UnderwritingPolicy/RenewalCancel/index.md" },
      { text: "再保分出：成数、溢额与摊回", link: "/docs/Backend/UnderwritingPolicy/Reinsurance/index.md" },
      { text: "实战：九张表、五个触发器、十八条断言", link: "/docs/Backend/UnderwritingPolicy/Practice/index.md" },
    ],
  },
];

// 质量管理工程
export const QualityManagement = [
  {
    text: "质量管理工程",
    link: "/docs/Backend/QualityManagement/index.md",
    items: [
      { text: "总览：七段链与三个「合格」", link: "/docs/Backend/QualityManagement/Overview/index.md" },
      { text: "规格、公差与能力指数：Cp、Cpk 与 Ppk", link: "/docs/Backend/QualityManagement/Specs/index.md" },
      { text: "抽样与检验计划：AQL、Ac/Re 与 OC 曲线", link: "/docs/Backend/QualityManagement/Sampling/index.md" },
      { text: "测量系统分析：GR&R、ndc 与误判", link: "/docs/Backend/QualityManagement/Measurement/index.md" },
      { text: "控制图与判异规则：控制限不是规格限", link: "/docs/Backend/QualityManagement/ControlChart/index.md" },
      { text: "不合格品与 MRB：四类处置与隔离三条件", link: "/docs/Backend/QualityManagement/Nonconformance/index.md" },
      { text: "纠正预防与 8D：围堵不是根因", link: "/docs/Backend/QualityManagement/CAPA/index.md" },
      { text: "批次谱系与召回：粒度的钱", link: "/docs/Backend/QualityManagement/Traceability/index.md" },
      { text: "质量成本：1-10-100 与四类账", link: "/docs/Backend/QualityManagement/CostOfQuality/index.md" },
      { text: "实战：九张表、四个触发器、十三条断言", link: "/docs/Backend/QualityManagement/Practice/index.md" },
    ],
  },
];

// 反洗钱与可疑交易监测工程
export const AMLCompliance = [
  {
    text: "反洗钱与可疑交易监测工程（页面待补）",
    items: [],
  },
];

// 台账已登记欠账：目录与全部 git 历史中都不存在，保留占位而不造页
export const LoanServicing = [
  {
    text: "信贷放款与还款服务工程（页面待补）",
    items: [],
  },
];

export const AcademicAffairs = [
  {
    text: "学籍、选课与排课工程",
    link: "/docs/Backend/AcademicAffairs/index.md",
    items: [
      { text: "总览：八段链与三个「过了没有」", link: "/docs/Backend/AcademicAffairs/Overview/index.md" },
      { text: "培养方案与课程库：方案不是一个文档，是一组带生效期的约束", link: "/docs/Backend/AcademicAffairs/Program/index.md" },
      { text: "排课与三资源冲突：课表不是 30 个格子，是 15 个两连格", link: "/docs/Backend/AcademicAffairs/Scheduling/index.md" },
      { text: "选课、容量与抽签：抢课的失败不只在「超选」", link: "/docs/Backend/AcademicAffairs/Enrollment/index.md" },
      { text: "考试安排与考场容量：同时段两门考试，只有学生自己知道", link: "/docs/Backend/AcademicAffairs/Exam/index.md" },
      { text: "成绩、重修与绩点换算：四个绩点口径，四个排名", link: "/docs/Backend/AcademicAffairs/Grade/index.md" },
      { text: "学分构成与毕业审核：总学分够、模块不够，是最贵的一种「够」", link: "/docs/Backend/AcademicAffairs/CreditAudit/index.md" },
      { text: "学籍异动与状态机：休学一年，学籍停在原地，成绩还在往里写", link: "/docs/Backend/AcademicAffairs/StatusChange/index.md" },
      { text: "成绩单、证明与快照：打印出去的那张纸必须能和系统对得上", link: "/docs/Backend/AcademicAffairs/Transcript/index.md" },
      { text: "实战：9 表 + 4 触发器 + 13 条断言", link: "/docs/Backend/AcademicAffairs/Practice/index.md" },
    ],
  },
];

// 配置、定价与报价工程
export const CPQ = [
  {
    text: "配置、定价与报价工程",
    link: "/docs/Backend/CPQ/index.md",
    items: [
      { text: "总览：七段链与三个「同一个数」", link: "/docs/Backend/CPQ/Overview/index.md" },
      { text: "产品模型与配置规则：648 个组合里只有 277 个是真的", link: "/docs/Backend/CPQ/Configuration/index.md" },
      { text: "价格册与定价模型：命中 11 条时谁赢", link: "/docs/Backend/CPQ/Pricing/index.md" },
      { text: "折扣瀑布与审批阈值：百分比之间不能相加", link: "/docs/Backend/CPQ/Discount/index.md" },
      { text: "报价单：版本与有效期是三个时钟", link: "/docs/Backend/CPQ/Quote/index.md" },
      { text: "审批与例外：四眼要用不同人计数", link: "/docs/Backend/CPQ/Approval/index.md" },
      { text: "条款、锁价与合同：冻的是四项承诺", link: "/docs/Backend/CPQ/Contract/index.md" },
      { text: "转单与履约衔接：一行报价能变三行订单", link: "/docs/Backend/CPQ/Ordering/index.md" },
      { text: "度量与验收：同一个赢单率四个分母", link: "/docs/Backend/CPQ/Metrics/index.md" },
      { text: "实战：十张表、四个触发器、十三条断言", link: "/docs/Backend/CPQ/Practice/index.md" },
    ],
  },
];

// 招投标与电子采购交易工程
export const BiddingTender = [
  {
    text: "招投标与电子采购交易工程",
    link: "/docs/Backend/BiddingTender/index.md",
    items: [
      { text: "总览：七段链与三个「公平」", link: "/docs/Backend/BiddingTender/Overview/index.md" },
      { text: "采购方式与限额：规避招标的四种形状", link: "/docs/Backend/BiddingTender/Method/index.md" },
      { text: "招标文件与资格条件：条件写下的那一刻，竞争范围就定了", link: "/docs/Backend/BiddingTender/Document/index.md" },
      { text: "公告、发售与澄清：五个期限落在两种「日」上", link: "/docs/Backend/BiddingTender/Timeline/index.md" },
      { text: "投标与保证金：钱没到账，标书就不算到", link: "/docs/Backend/BiddingTender/Bid/index.md" },
      { text: "开标与解密：同一秒钟，两台机器两个答案", link: "/docs/Backend/BiddingTender/Opening/index.md" },
      { text: "评标、专家与评分：去不去极值，冠军会换人", link: "/docs/Backend/BiddingTender/Evaluation/index.md" },
      { text: "定标、公示与合同：三个 3 日、一个 30 日", link: "/docs/Backend/BiddingTender/Award/index.md" },
      { text: "围标串标识别：召回 65% 的规则看起来最准", link: "/docs/Backend/BiddingTender/Collusion/index.md" },
      { text: "实战：11 表 + 8 触发器 + 19 条断言", link: "/docs/Backend/BiddingTender/Practice/index.md" },
    ],
  },
];

// 招聘与人才获取工程
export const Recruiting = [
  {
    text: "招聘与人才获取工程",
    link: "/docs/Backend/Recruiting/index.md",
    items: [
      { text: "总览：七段链与三个「同一个人」", link: "/docs/Backend/Recruiting/Overview/index.md" },
      { text: "招聘需求与编制：编制是一条会被消耗的水位线", link: "/docs/Backend/Recruiting/Requisition/index.md" },
      { text: "渠道、人才库与归因：量的冠军不是质的冠军", link: "/docs/Backend/Recruiting/Sourcing/index.md" },
      { text: "简历解析与筛选：筛掉的 2,081 条里有 333 条误杀", link: "/docs/Backend/Recruiting/Screening/index.md" },
      { text: "面试排期与日历：排一场要 23 次尝试", link: "/docs/Backend/Recruiting/Interview/index.md" },
      { text: "评估、评分卡与校准：3 分宽严换掉半个及格名单", link: "/docs/Backend/Recruiting/Evaluation/index.md" },
      { text: "Offer 与录用审批：超发倍数只由接受率决定", link: "/docs/Backend/Recruiting/Offer/index.md" },
      { text: "背调与入职交接：账面 100% 与实际 92.98%", link: "/docs/Backend/Recruiting/Handoff/index.md" },
      { text: "常见问题与自查清单：十二问 + 十二条", link: "/docs/Backend/Recruiting/FAQ/index.md" },
      { text: "实战：10 表 + 4 触发器 + 22 条断言", link: "/docs/Backend/Recruiting/Practice/index.md" },
    ],
  },
];

// 车队运输与调度工程
export const FleetTransport = [
  {
    text: "车队运输与调度工程",
    link: "/docs/Backend/FleetTransport/index.md",
    items: [
      { text: "总览：三个「装了多少」与三个「跑了多少」", link: "/docs/Backend/FleetTransport/Overview/index.md" },
      { text: "运输需求与计费重：抛比是合同里最贵的一行", link: "/docs/Backend/FleetTransport/Demand/index.md" },
      { text: "配载与装载：三个口径取最小", link: "/docs/Backend/FleetTransport/Loading/index.md" },
      { text: "派车与调度：五道闸门的顺序不能换", link: "/docs/Backend/FleetTransport/Dispatch/index.md" },
      { text: "在途与轨迹：里程没有真值，只有三个口径", link: "/docs/Backend/FleetTransport/Tracking/index.md" },
      { text: "签收与回单：结算的唯一钥匙", link: "/docs/Backend/FleetTransport/ProofOfDelivery/index.md" },
      { text: "运费结算：四段构成与四类差异", link: "/docs/Backend/FleetTransport/Settlement/index.md" },
      { text: "成本与时效：空驶是一段有单价的里程", link: "/docs/Backend/FleetTransport/Cost/index.md" },
      { text: "实战：九张表、三个触发器、十三条断言", link: "/docs/Backend/FleetTransport/Practice/index.md" },
      { text: "常见问题：先问哪一段的数不对", link: "/docs/Backend/FleetTransport/FAQ/index.md" },
    ],
  },
];

// 充电桩运营与计费
export const ChargingNetwork = [
  {
    text: "充电桩运营与计费工程",
    link: "/docs/Backend/ChargingNetwork/index.md",
    items: [
      { text: "总览：三个「充了多少度」与三个「该收多少」", link: "/docs/Backend/ChargingNetwork/Overview/index.md" },
      { text: "站址与桩资产：一把枪的边界在哪", link: "/docs/Backend/ChargingNetwork/SiteAsset/index.md" },
      { text: "接入与协议：桩不在线时谁记账", link: "/docs/Backend/ChargingNetwork/ProtocolAccess/index.md" },
      { text: "启充与鉴权：谁证明这枪该给他用", link: "/docs/Backend/ChargingNetwork/SessionAuth/index.md" },
      { text: "充电与计量：电表、积分、抄见三个数", link: "/docs/Backend/ChargingNetwork/Metering/index.md" },
      { text: "分时与账单：一单跨两个时段怎么拆", link: "/docs/Backend/ChargingNetwork/TariffBilling/index.md" },
      { text: "结算与分成：车主付的一笔钱分给谁", link: "/docs/Backend/ChargingNetwork/SettlementSplit/index.md" },
      { text: "运维与可用率：在线率骗人的地方", link: "/docs/Backend/ChargingNetwork/Operations/index.md" },
      { text: "实战：十张表、四个触发器、十五条断言", link: "/docs/Backend/ChargingNetwork/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ChargingNetwork/FAQ/index.md" },
    ],
  },
];

export const Recommerce = [
  {
    text: "二手回收与以旧换新工程",
    link: "/docs/Backend/Recommerce/index.md",
    items: [
      { text: "总览：一台机器的四本账", link: "/docs/Backend/Recommerce/Overview/index.md" },
      { text: "报价：基准价、档位与四项扣减", link: "/docs/Backend/Recommerce/Quote/index.md" },
      { text: "质检：四项检测与争议处理", link: "/docs/Backend/Recommerce/Inspection/index.md" },
      { text: "结算：三条通道与抵扣券负债", link: "/docs/Backend/Recommerce/Settlement/index.md" },
      { text: "翻新：工单、良品率与成本归集", link: "/docs/Backend/Recommerce/Refurbishment/index.md" },
      { text: "上架：一物一码与分级定价", link: "/docs/Backend/Recommerce/Listing/index.md" },
      { text: "再售与保修：时钟从哪天开始", link: "/docs/Backend/Recommerce/Warranty/index.md" },
      { text: "擦除与合规：四道闸门", link: "/docs/Backend/Recommerce/DataWipe/index.md" },
      { text: "实战：十张表、四个触发器、十八条断言", link: "/docs/Backend/Recommerce/Practice/index.md" },
      { text: "常见问题与最佳实践", link: "/docs/Backend/Recommerce/FAQ/index.md" },
    ],
  },
];

export const LodgingOps = [
  {
    text: "酒店与民宿的房态、房价与渠道对账工程",
    link: "/docs/Backend/LodgingOps/index.md",
    items: [
      { text: "总览：一间房的四本账", link: "/docs/Backend/LodgingOps/Overview/index.md" },
      { text: "房型、物理房与房态", link: "/docs/Backend/LodgingOps/RoomModel/index.md" },
      { text: "可售库存与超售额度", link: "/docs/Backend/LodgingOps/Availability/index.md" },
      { text: "日历价、限制与连住", link: "/docs/Backend/LodgingOps/RateCalendar/index.md" },
      { text: "预订、担保与超售处置", link: "/docs/Backend/LodgingOps/Booking/index.md" },
      { text: "入住、换房与在住账", link: "/docs/Backend/LodgingOps/Checkin/index.md" },
      { text: "夜审与营业日切", link: "/docs/Backend/LodgingOps/NightAudit/index.md" },
      { text: "取消、no-show 与罚金", link: "/docs/Backend/LodgingOps/Cancellation/index.md" },
      { text: "渠道对账与佣金", link: "/docs/Backend/LodgingOps/ChannelRecon/index.md" },
      { text: "实战：11 张表、4 个触发器、8 条断言", link: "/docs/Backend/LodgingOps/Practice/index.md" },
    ],
  },
];

export const CustomsTrade = [
  {
    text: "报关与进出口合规工程",
    link: "/docs/Backend/CustomsTrade/index.md",
    items: [
      { text: "总览：六个口径与一套单据", link: "/docs/Backend/CustomsTrade/Overview/index.md" },
      { text: "商品归类：一个商品为什么会有三个税号", link: "/docs/Backend/CustomsTrade/Classification/index.md" },
      { text: "完税价格：四个加项与一次乘法", link: "/docs/Backend/CustomsTrade/Valuation/index.md" },
      { text: "申报与四单一致", link: "/docs/Backend/CustomsTrade/Declaration/index.md" },
      { text: "三税计征：关税、消费税、增值税", link: "/docs/Backend/CustomsTrade/Duty/index.md" },
      { text: "原产地规则：RVC、CTC 与累积", link: "/docs/Backend/CustomsTrade/Origin/index.md" },
      { text: "加工贸易：手册、单耗与核销", link: "/docs/Backend/CustomsTrade/ProcessingTrade/index.md" },
      { text: "查验、放行与结关", link: "/docs/Backend/CustomsTrade/Release/index.md" },
      { text: "实战：十张表、五个触发器、十六条断言", link: "/docs/Backend/CustomsTrade/Practice/index.md" },
      { text: "常见问题：差额先查哪一句", link: "/docs/Backend/CustomsTrade/FAQ/index.md" },
    ],
  },
];

export const GameMatchmaking = [
  {
    text: "游戏匹配与赛季竞技工程",
    link: "/docs/Backend/GameMatchmaking/index.md",
    items: [
      { text: "总览：三个「他有多强」与七个写入点", link: "/docs/Backend/GameMatchmaking/Overview/index.md" },
      { text: "匹配池与分层", link: "/docs/Backend/GameMatchmaking/Pool/index.md" },
      { text: "评分与 MMR：K 值的取舍", link: "/docs/Backend/GameMatchmaking/Rating/index.md" },
      { text: "配对与匹配质量：窗口曲线", link: "/docs/Backend/GameMatchmaking/Match/index.md" },
      { text: "对局结算与幂等", link: "/docs/Backend/GameMatchmaking/Settlement/index.md" },
      { text: "赛季与软重置", link: "/docs/Backend/GameMatchmaking/Season/index.md" },
      { text: "排行榜与名次", link: "/docs/Backend/GameMatchmaking/Leaderboard/index.md" },
      { text: "公平性与反作弊", link: "/docs/Backend/GameMatchmaking/Integrity/index.md" },
      { text: "实战：九张表、三个触发器、十三条断言", link: "/docs/Backend/GameMatchmaking/Practice/index.md" },
      { text: "常见问题：先问哪一段的数不对", link: "/docs/Backend/GameMatchmaking/FAQ/index.md" },
    ],
  },
];

// 主数据与数据治理工程（第 262 天）
export const MasterDataHub = [
  {
    text: "主数据与数据治理工程",
    link: "/docs/Backend/MasterDataHub/index.md",
    items: [
      { text: "总览：三个口径与七个写入点", link: "/docs/Backend/MasterDataHub/Overview/index.md" },
      { text: "标识建模：一物多码与全局 ID", link: "/docs/Backend/MasterDataHub/IdentityModeling/index.md" },
      { text: "黄金记录：字段级归属与 survivorship", link: "/docs/Backend/MasterDataHub/GoldenRecord/index.md" },
      { text: "版本与生效期：区间不是字段", link: "/docs/Backend/MasterDataHub/Versioning/index.md" },
      { text: "分发与幂等：一次变更扇出 N 份", link: "/docs/Backend/MasterDataHub/Distribution/index.md" },
      { text: "回执与收敛：收到 ≠ 生效 ≠ 可复核", link: "/docs/Backend/MasterDataHub/AckReceipt/index.md" },
      { text: "变更传播：部分更新、墓碑与回声", link: "/docs/Backend/MasterDataHub/ChangePropagation/index.md" },
      { text: "对账四形状与净额陷阱", link: "/docs/Backend/MasterDataHub/Reconciliation/index.md" },
      { text: "实战：九表三触发器十三条断言", link: "/docs/Backend/MasterDataHub/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MasterDataHub/FAQ/index.md" },
    ],
  },
];

// 税务与发票工程
export const TaxInvoice = [
  {
    text: "税务与发票工程",
    link: "/docs/Backend/TaxInvoice/index.md",
    items: [
      { text: "总览：七段链、三个「多少钱」与五个安静的失败", link: "/docs/Backend/TaxInvoice/Overview/index.md" },
      { text: "税目与税率：一张有生效期的台账", link: "/docs/Backend/TaxInvoice/TaxCatalog/index.md" },
      { text: "价税分离：切分点比公式重要", link: "/docs/Backend/TaxInvoice/PriceTaxSplit/index.md" },
      { text: "开具：号码、额度与要素", link: "/docs/Backend/TaxInvoice/InvoiceIssue/index.md" },
      { text: "红冲与作废：钱已经出去了还能改", link: "/docs/Backend/TaxInvoice/RedFlush/index.md" },
      { text: "进项抵扣：勾选、转出与留抵", link: "/docs/Backend/TaxInvoice/InputDeduction/index.md" },
      { text: "申报：销项、进项与留抵的闭环", link: "/docs/Backend/TaxInvoice/TaxFiling/index.md" },
      { text: "比对：账、票、税三套数", link: "/docs/Backend/TaxInvoice/Reconciliation/index.md" },
      { text: "实战：十张表、十八条约束与十六项断言", link: "/docs/Backend/TaxInvoice/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/TaxInvoice/FAQ/index.md" },
    ],
  },
];

// 内容审核与安全策略工程
export const ContentModeration = [
  {
    text: "内容审核与安全策略工程",
    link: "/docs/Backend/ContentModeration/index.md",
    items: [
      { text: "总览：四条边界、五个安静的失败与最小起步", link: "/docs/Backend/ContentModeration/Overview/index.md" },
      { text: "接入与提交契约：同一条内容只该被审一次", link: "/docs/Backend/ContentModeration/Intake/index.md" },
      { text: "文本对抗与归一化：救回 5 类变体，漏掉 1 类", link: "/docs/Backend/ContentModeration/TextNormalization/index.md" },
      { text: "媒体审核：抽帧密度就是漏放率", link: "/docs/Backend/ContentModeration/MediaModeration/index.md" },
      { text: "策略判定与阈值：两条线，不是一个数", link: "/docs/Backend/ContentModeration/PolicyVerdict/index.md" },
      { text: "人审队列：ρ 超过 0.85 之后，加人不线性", link: "/docs/Backend/ContentModeration/ReviewQueue/index.md" },
      { text: "处置与撤销：删了之后怎么放回来", link: "/docs/Backend/ContentModeration/Enforcement/index.md" },
      { text: "度量与成本：四个数，缺一个就会被单独解释", link: "/docs/Backend/ContentModeration/Metrics/index.md" },
      { text: "实战：十三张表、四条触发器与十六项断言", link: "/docs/Backend/ContentModeration/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ContentModeration/FAQ/index.md" },
    ],
  },
];

// 告警判定与响应工程
export const AlertJudgment = [
  {
    text: "告警判定与响应工程",
    link: "/docs/Backend/AlertJudgment/index.md",
    items: [
      { text: "总览：三个「这条告警」与五个安静的失败", link: "/docs/Backend/AlertJudgment/Overview/index.md" },
      { text: "评估时刻与窗口：你读到的不是「现在」", link: "/docs/Backend/AlertJudgment/EvaluationWindow/index.md" },
      { text: "规则状态机与 for：点数怎么变事件数", link: "/docs/Backend/AlertJudgment/RuleState/index.md" },
      { text: "指纹与告警身份：一条，还是一串", link: "/docs/Backend/AlertJudgment/Fingerprint/index.md" },
      { text: "分组与通知聚合：分组键才是主开关", link: "/docs/Backend/AlertJudgment/Grouping/index.md" },
      { text: "抑制与静默：让一部分告警不说话", link: "/docs/Backend/AlertJudgment/Inhibition/index.md" },
      { text: "路由、值班与升级：从发出去到有人负责", link: "/docs/Backend/AlertJudgment/Routing/index.md" },
      { text: "噪声治理与告警预算：精度不是调出来的", link: "/docs/Backend/AlertJudgment/Noise/index.md" },
      { text: "恢复判定与闭环：早关一次等于开两次单", link: "/docs/Backend/AlertJudgment/Recovery/index.md" },
      { text: "实战：九张表、三条触发器与九条断言", link: "/docs/Backend/AlertJudgment/Practice/index.md" },
      { text: "常见问题：八个判断题", link: "/docs/Backend/AlertJudgment/FAQ/index.md" },
    ],
  },
];

// 报表与自助分析工程
export const ReportAnalytics = [
  {
    text: "报表与自助分析工程",
    link: "/docs/Backend/ReportAnalytics/index.md",
    items: [
      { text: "总览：三个「这张报表」与五个安静的失败", link: "/docs/Backend/ReportAnalytics/Overview/index.md" },
      { text: "报表定义与版本：发布即冻结", link: "/docs/Backend/ReportAnalytics/ReportDefinition/index.md" },
      { text: "数据集、关联与粒度：一张报表的「分母」", link: "/docs/Backend/ReportAnalytics/DataSet/index.md" },
      { text: "即席查询：预估、超时与分页", link: "/docs/Backend/ReportAnalytics/AdHocQuery/index.md" },
      { text: "预聚合命中与缓存：只记命中率等于只记好消息", link: "/docs/Backend/ReportAnalytics/AggregateHit/index.md" },
      { text: "下钻与行列级权限：过滤发生在哪一步", link: "/docs/Backend/ReportAnalytics/DrillPermission/index.md" },
      { text: "导出、限额与脱敏：文件是最容易失控的副本", link: "/docs/Backend/ReportAnalytics/ExportQuota/index.md" },
      { text: "订阅、快照与重发：发给谁、发哪一刻的数", link: "/docs/Backend/ReportAnalytics/ScheduleSnapshot/index.md" },
      { text: "实战：六张表、两个触发器与八条断言", link: "/docs/Backend/ReportAnalytics/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/ReportAnalytics/FAQ/index.md" },
    ],
  },
];

// 审计留痕与合规取证工程
export const AuditForensics = [
  {
    text: "审计留痕与合规取证工程",
    link: "/docs/Backend/AuditForensics/index.md",
    items: [
      { text: "总览：三个「这条记录」与五个安静的失败", link: "/docs/Backend/AuditForensics/Overview/index.md" },
      { text: "事件模型：留什么、留多细、留多久", link: "/docs/Backend/AuditForensics/EventModel/index.md" },
      { text: "不可篡改：三档强度与「能证伪什么」", link: "/docs/Backend/AuditForensics/Immutability/index.md" },
      { text: "完整性校验：全链、分段与截断盲区", link: "/docs/Backend/AuditForensics/IntegrityCheck/index.md" },
      { text: "取证导出：证据包、清单与可复现", link: "/docs/Backend/AuditForensics/ForensicExport/index.md" },
      { text: "保管链与时间线重建", link: "/docs/Backend/AuditForensics/CustodyChain/index.md" },
      { text: "留存与销毁：法定保留撞上删除权", link: "/docs/Backend/AuditForensics/RetentionDisposal/index.md" },
      { text: "四眼原则与审计访问", link: "/docs/Backend/AuditForensics/FourEyes/index.md" },
      { text: "实战：十张表、七个触发器与十一条断言", link: "/docs/Backend/AuditForensics/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/AuditForensics/FAQ/index.md" },
    ],
  },
];

// 图数据与关系计算工程
export const GraphRelation = [
  {
    text: "图数据与关系计算工程",
    link: "/docs/Backend/GraphRelation/index.md",
    items: [
      { text: "总览：三个「这条关系」与五个安静的失败", link: "/docs/Backend/GraphRelation/Overview/index.md" },
      { text: "关系建模：谁是节点、谁是边", link: "/docs/Backend/GraphRelation/RelationModel/index.md" },
      { text: "边写入：双向、幂等与孤儿边", link: "/docs/Backend/GraphRelation/EdgeWrite/index.md" },
      { text: "三种关系存储：邻接表、闭包表、物化路径", link: "/docs/Backend/GraphRelation/StorageForm/index.md" },
      { text: "多跳遍历：终止性、放大与分层 BFS", link: "/docs/Backend/GraphRelation/Traversal/index.md" },
      { text: "超点与切分：两万条出边的那一个节点", link: "/docs/Backend/GraphRelation/SuperNode/index.md" },
      { text: "路径与中心性：最短路径、PageRank 与社区", link: "/docs/Backend/GraphRelation/PathAlgorithm/index.md" },
      { text: "一致性与快照：读到的图是哪一刻的", link: "/docs/Backend/GraphRelation/Snapshot/index.md" },
      { text: "服务化：在线多跳、预计算与超时预算", link: "/docs/Backend/GraphRelation/Serving/index.md" },
      { text: "实战：七张表、两个触发器与十条断言", link: "/docs/Backend/GraphRelation/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/GraphRelation/FAQ/index.md" },
    ],
  },
];

// 离线批次与补数工程
export const BatchPipeline = [
  {
    text: "离线批次与补数工程",
    link: "/docs/Backend/BatchPipeline/index.md",
    items: [
      { text: "总览：三个日期、三种成功与五个安静的失败", link: "/docs/Backend/BatchPipeline/Overview/index.md" },
      { text: "批次与实例：作业、运行、尝试与分区", link: "/docs/Backend/BatchPipeline/BatchInstance/index.md" },
      { text: "分区写入：覆盖、空窗与原子提交", link: "/docs/Backend/BatchPipeline/PartitionWrite/index.md" },
      { text: "依赖与就绪：任务级还是分区级", link: "/docs/Backend/BatchPipeline/Dependency/index.md" },
      { text: "就绪与门禁：四条判据各自的盲区", link: "/docs/Backend/BatchPipeline/ReadinessGate/index.md" },
      { text: "补数与回刷：级联、顺序与隔离", link: "/docs/Backend/BatchPipeline/Backfill/index.md" },
      { text: "SLA 与就绪预算：07:00 之前的时间去哪了", link: "/docs/Backend/BatchPipeline/SlaBudget/index.md" },
      { text: "重跑与对账：四个数怎么核平", link: "/docs/Backend/BatchPipeline/Reconcile/index.md" },
      { text: "实战：十张表、五个触发器与十九条断言", link: "/docs/Backend/BatchPipeline/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/BatchPipeline/FAQ/index.md" },
    ],
  },
];

// 密钥与凭据管理工程（运行时层）
export const SecretRuntime = [
  {
    text: "密钥与凭据管理工程",
    link: "/docs/Backend/SecretRuntime/index.md",
    items: [
      { text: "总览：三个「这把密钥」与六个安静的失败", link: "/docs/Backend/SecretRuntime/Overview/index.md" },
      { text: "密钥分层与信封加密：KEK、DEK 与密文格式", link: "/docs/Backend/SecretRuntime/Layering/index.md" },
      { text: "版本绑定：密文必须自己说清用了哪把密钥", link: "/docs/Backend/SecretRuntime/VersionBinding/index.md" },
      { text: "凭据分发与进程内缓存：TTL 是安全参数", link: "/docs/Backend/SecretRuntime/Distribution/index.md" },
      { text: "轮换窗口：双版本并存期怎么定、怎么关", link: "/docs/Backend/SecretRuntime/RotationWindow/index.md" },
      { text: "吊销传播：从「点了吊销」到「真的不能用」", link: "/docs/Backend/SecretRuntime/Revocation/index.md" },
      { text: "重加密与旧版本保留：为什么密文比密钥活得久", link: "/docs/Backend/SecretRuntime/Rekey/index.md" },
      { text: "泄露影响面：把「最小权限」算成一笔账", link: "/docs/Backend/SecretRuntime/BlastRadius/index.md" },
      { text: "实战：十张表、四个触发器与十条断言", link: "/docs/Backend/SecretRuntime/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/SecretRuntime/FAQ/index.md" },
    ],
  },
];

// 全球化与时区本地化工程（服务端时间/地区层；含两个日期时间 API 版本目录）
export const Globalization = [
  {
    text: "全球化与时区本地化工程",
    link: "/docs/Backend/Globalization/index.md",
    items: [
      { text: "总览：三个「现在是几点」与六个安静的失败", link: "/docs/Backend/Globalization/Overview/index.md" },
      { text: "时间模型：一行记录要回答的四个问题", link: "/docs/Backend/Globalization/TimeModel/index.md" },
      { text: "时区与夏令时：折叠、间隙和固定偏移的账", link: "/docs/Backend/Globalization/TimeZoneDST/index.md" },
      { text: "地区与语言协商：优先级链必须写死", link: "/docs/Backend/Globalization/LocaleNegotiation/index.md" },
      { text: "营业日与日切：同一天不是同一个日期", link: "/docs/Backend/Globalization/CalendarAndCutoff/index.md" },
      { text: "地区合规与数据驻留：驻留键是写入约束", link: "/docs/Backend/Globalization/RegionalCompliance/index.md" },
      { text: "按地区灰度开通：一个 UTC 时刻，不是一个本地零点", link: "/docs/Backend/Globalization/RolloutByRegion/index.md" },
      { text: "旧版日期时间 API（仅存量项目使用）", link: "/docs/Backend/Globalization/LegacyDateTime/index.md" },
      { text: "当前主线日期时间 API", link: "/docs/Backend/Globalization/ModernDateTime/index.md" },
      { text: "实战：五张表、十条断言与一个反向探针", link: "/docs/Backend/Globalization/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/Globalization/FAQ/index.md" },
    ],
  },
];

// 事件驱动集成与 CDC 工程（集成契约层；含两个采集栈版本目录）
export const EventIntegration = [
  {
    text: "事件驱动集成与 CDC 工程",
    link: "/docs/Backend/EventIntegration/index.md",
    items: [
      { text: "事务边界：双写、发件箱与读日志", link: "/docs/Backend/EventIntegration/TransactionBoundary/index.md" },
      { text: "事件契约：信封、解释版本与 DDL 联动", link: "/docs/Backend/EventIntegration/EventContract/index.md" },
      { text: "顺序与分区键：有序的边界", link: "/docs/Backend/EventIntegration/OrderingPartition/index.md" },
      { text: "投递语义与去重：至少一次之后", link: "/docs/Backend/EventIntegration/DeliveryDedup/index.md" },
      { text: "全量与增量的接缝：丢、重、回退", link: "/docs/Backend/EventIntegration/SnapshotHandoff/index.md" },
      { text: "回放、重建与跨系统对账", link: "/docs/Backend/EventIntegration/ReplayReconcile/index.md" },
      { text: "旧版采集栈（仅存量项目使用）", link: "/docs/Backend/EventIntegration/LegacyConnector/index.md" },
      { text: "当前主线采集栈", link: "/docs/Backend/EventIntegration/ModernConnector/index.md" },
      { text: "实战：一张事件表、十条断言与一个反向探针", link: "/docs/Backend/EventIntegration/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/EventIntegration/FAQ/index.md" },
    ],
  },
];

export const MatchingEngine = [
  {
    text: "交易撮合与订单簿工程",
    link: "/docs/Backend/MatchingEngine/index.md",
    items: [
      { text: "总览：撮合是一台确定性状态机", link: "/docs/Backend/MatchingEngine/Overview/index.md" },
      { text: "订单簿：价位、队列与最值索引", link: "/docs/Backend/MatchingEngine/OrderBook/index.md" },
      { text: "撮合规则族：优先级、订单类型与集合竞价", link: "/docs/Backend/MatchingEngine/Matching/index.md" },
      { text: "序号与重放：怎么证明当时的状态", link: "/docs/Backend/MatchingEngine/Sequencing/index.md" },
      { text: "交易前风控：可用、冻结与已花", link: "/docs/Backend/MatchingEngine/RiskGate/index.md" },
      { text: "行情分发：增量、缺口与快照", link: "/docs/Backend/MatchingEngine/MarketData/index.md" },
      { text: "日终对账：逐键比，不比总额", link: "/docs/Backend/MatchingEngine/Reconciliation/index.md" },
      { text: "延迟与容量：先量分段", link: "/docs/Backend/MatchingEngine/Latency/index.md" },
      { text: "实战：一个能跑的最小撮合内核", link: "/docs/Backend/MatchingEngine/Practice/index.md" },
      { text: "速查与排障：八个现象", link: "/docs/Backend/MatchingEngine/FAQ/index.md" },
      { text: "旧代：FIX 文本协议（仅存量项目使用）", link: "/docs/Backend/MatchingEngine/ProtocolFIX/index.md" },
      { text: "当前主线：定长二进制", link: "/docs/Backend/MatchingEngine/ProtocolSBE/index.md" },
    ],
  },
];

// 餐饮外卖与即时配送工程（履约链；四口径完成与七段写入点）
export const FoodDelivery = [
  {
    text: "餐饮外卖与即时配送工程",
    link: "/docs/Backend/FoodDelivery/index.md",
    items: [
      { text: "总览：四个完成与七段链", link: "/docs/Backend/FoodDelivery/Overview/index.md" },
      { text: "门店与菜单", link: "/docs/Backend/FoodDelivery/StoreMenu/index.md" },
      { text: "下单与支付", link: "/docs/Backend/FoodDelivery/Ordering/index.md" },
      { text: "派单与接单", link: "/docs/Backend/FoodDelivery/Dispatch/index.md" },
      { text: "出餐与取餐", link: "/docs/Backend/FoodDelivery/KitchenPickup/index.md" },
      { text: "配送与签收", link: "/docs/Backend/FoodDelivery/Delivery/index.md" },
      { text: "退款与售后", link: "/docs/Backend/FoodDelivery/AfterSale/index.md" },
      { text: "佣金与结算", link: "/docs/Backend/FoodDelivery/Settlement/index.md" },
      { text: "实战：九表三触发器十三条断言", link: "/docs/Backend/FoodDelivery/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/FoodDelivery/FAQ/index.md" },
    ],
  },
];

// 停车与停车计费工程（七段链；四口径在场与六个安静失败）
export const ParkingOperations = [
  {
    text: "停车与停车计费工程",
    link: "/docs/Backend/ParkingOperations/index.md",
    items: [
      { text: "总览：四个在场与七段链", link: "/docs/Backend/ParkingOperations/Overview/index.md" },
      { text: "环境与设备基线", link: "/docs/Backend/ParkingOperations/Environment/index.md" },
      { text: "核心概念与数据模型", link: "/docs/Backend/ParkingOperations/CoreConcepts/index.md" },
      { text: "入场：识别与抬杆", link: "/docs/Backend/ParkingOperations/Entry/index.md" },
      { text: "停放：地磁与月卡", link: "/docs/Backend/ParkingOperations/Parking/index.md" },
      { text: "出场：免费边界与跨零点", link: "/docs/Backend/ParkingOperations/Exit/index.md" },
      { text: "计费引擎：分段与封顶", link: "/docs/Backend/ParkingOperations/RateEngine/index.md" },
      { text: "支付与对账", link: "/docs/Backend/ParkingOperations/Payment/index.md" },
      { text: "实战：九表三触发器十五条断言", link: "/docs/Backend/ParkingOperations/Practice/index.md" },
      { text: "常见问题", link: "/docs/Backend/ParkingOperations/FAQ/index.md" },
    ],
  },
];

// 城市公共事业计费与抄表结算工程（七段链；四个「完成」与七个安静失败）
export const UtilityBilling = [
  {
    text: "城市公共事业计费与抄表结算工程",
    link: "/docs/Backend/UtilityBilling/index.md",
    items: [
      { text: "总览：四个「完成」与七段链", link: "/docs/Backend/UtilityBilling/Overview/index.md" },
      { text: "环境与介质、倍率、价目版本基线", link: "/docs/Backend/UtilityBilling/Environment/index.md" },
      { text: "核心概念：底数、用量、账期、价目", link: "/docs/Backend/UtilityBilling/CoreConcepts/index.md" },
      { text: "抄表：估抄、换表分段与更正留痕", link: "/docs/Backend/UtilityBilling/MeterReading/index.md" },
      { text: "计价：阶梯累进与峰平谷", link: "/docs/Backend/UtilityBilling/Tariff/index.md" },
      { text: "出账：账期切点与滞纳金起算日", link: "/docs/Backend/UtilityBilling/Billing/index.md" },
      { text: "收费：预缴抵扣与部分缴费销账顺序", link: "/docs/Backend/UtilityBilling/Collection/index.md" },
      { text: "对账：四形状与双向绝对差", link: "/docs/Backend/UtilityBilling/Reconciliation/index.md" },
      { text: "实战：九表三触发器十二条断言", link: "/docs/Backend/UtilityBilling/Practice/index.md" },
      { text: "常见问题", link: "/docs/Backend/UtilityBilling/FAQ/index.md" },
    ],
  },
];
// 冷链物流与温控追溯工程（七段链；四个温度口径与七个安静失败）
export const ColdChain = [
  {
    text: "冷链物流与温控追溯工程",
    link: "/docs/Backend/ColdChain/index.md",
    items: [
      { text: "总览：四个「完成」与七段链", link: "/docs/Backend/ColdChain/Overview/index.md" },
      { text: "环境与设备基线：位置、校准与两张时钟", link: "/docs/Backend/ColdChain/Environment/index.md" },
      { text: "核心概念：库温、货温、MKT 与偏差", link: "/docs/Backend/ColdChain/CoreConcepts/index.md" },
      { text: "预冷与出库：超标集中在前 180 分钟", link: "/docs/Backend/ColdChain/PreCool/index.md" },
      { text: "装车：开门三段与探头位置", link: "/docs/Backend/ColdChain/Loading/index.md" },
      { text: "在途采样：间隔、丢点与时钟", link: "/docs/Backend/ColdChain/InTransit/index.md" },
      { text: "到货、争议与索赔", link: "/docs/Backend/ColdChain/Arrival/index.md" },
      { text: "偏差处置：隔离、评估、放行与留证", link: "/docs/Backend/ColdChain/Excursion/index.md" },
      { text: "实战：九表三触发器十四条断言", link: "/docs/Backend/ColdChain/Practice/index.md" },
      { text: "常见问题：十个口径争议", link: "/docs/Backend/ColdChain/FAQ/index.md" },
    ],
  },
];

// 航空客运与常旅客里程结算工程（七段链；四个「完成」与两代分销版本目录）
export const AirlineOperations = [
  {
    text: "航空客运与常旅客里程结算工程",
    link: "/docs/Backend/AirlineOperations/index.md",
    items: [
      { text: "总览：七段链与四个安静失败", link: "/docs/Backend/AirlineOperations/Overview/index.md" },
      { text: "订座与超售：PNR 的三种库存", link: "/docs/Backend/AirlineOperations/Booking/index.md" },
      { text: "支付与出票：弃票与幂等", link: "/docs/Backend/AirlineOperations/PaymentTicketing/index.md" },
      { text: "值机与登机：no-show 与拒载", link: "/docs/Backend/AirlineOperations/CheckInBoard/index.md" },
      { text: "运价、燃油与退改签", link: "/docs/Backend/AirlineOperations/FarePricing/index.md" },
      { text: "里程累积：距离 × 舱位率", link: "/docs/Backend/AirlineOperations/MileageAccrual/index.md" },
      { text: "里程兑换与负债", link: "/docs/Backend/AirlineOperations/Redemption/index.md" },
      { text: "结算对账：四形状与净额陷阱", link: "/docs/Backend/AirlineOperations/Settlement/index.md" },
      { text: "实战：9 表 3 触发器 14 断言", link: "/docs/Backend/AirlineOperations/Practice/index.md" },
      { text: "常见问题", link: "/docs/Backend/AirlineOperations/FAQ/index.md" },
      { text: "旧版栈 · LegacyGDS（仅存量项目使用 · 已停止新增）", link: "/docs/Backend/AirlineOperations/LegacyGDS/index.md" },
      { text: "当前主线 · ModernNDC", link: "/docs/Backend/AirlineOperations/ModernNDC/index.md" },
    ],
  },
];

// 医疗废物转移联单与处置追溯工程（七段链；四口径重量与四个安静失败）
export const MedicalWasteManifest = [
  {
    text: "医疗废物转移联单与处置追溯工程",
    link: "/docs/Backend/MedicalWasteManifest/index.md",
    items: [
      { text: "总览：七段链与四个安静失败", link: "/docs/Backend/MedicalWasteManifest/Overview/index.md" },
      { text: "分类与废物代码", link: "/docs/Backend/MedicalWasteManifest/Classification/index.md" },
      { text: "暂存计时与包装", link: "/docs/Backend/MedicalWasteManifest/Storage/index.md" },
      { text: "转移联单：电子为主纸质兜底", link: "/docs/Backend/MedicalWasteManifest/Transfer/index.md" },
      { text: "运输与相关方责任", link: "/docs/Backend/MedicalWasteManifest/Transport/index.md" },
      { text: "接受判定与重大差异", link: "/docs/Backend/MedicalWasteManifest/Acceptance/index.md" },
      { text: "处置去向与豁免", link: "/docs/Backend/MedicalWasteManifest/Disposal/index.md" },
      { text: "四口径对账与收费", link: "/docs/Backend/MedicalWasteManifest/Reconciliation/index.md" },
      { text: "实战：九表三触发器十一断言", link: "/docs/Backend/MedicalWasteManifest/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/MedicalWasteManifest/FAQ/index.md" },
      { text: "旧版 · LegacyPaper（纸质联单代 · 仅存量与故障兜底）", link: "/docs/Backend/MedicalWasteManifest/LegacyPaper/index.md" },
      { text: "当前主线 · ModernElectronic（电子联单代）", link: "/docs/Backend/MedicalWasteManifest/ModernElectronic/index.md" },
    ],
  },
];

// 港口集装箱码头与堆场调度工程（七段链；四个「完成」与两代作业证据版本目录）
export const PortContainerOps = [
  {
    text: "港口集装箱码头与堆场调度工程",
    link: "/docs/Backend/PortContainerOps/index.md",
    items: [
      { text: "总览：七段链与四个安静失败", link: "/docs/Backend/PortContainerOps/Overview/index.md" },
      { text: "泊位计划：等泊的三个口径", link: "/docs/Backend/PortContainerOps/BerthPlan/index.md" },
      { text: "装卸与理货：四口径的诞生", link: "/docs/Backend/PortContainerOps/LoadDischarge/index.md" },
      { text: "堆场箱位与翻箱", link: "/docs/Backend/PortContainerOps/YardSlotting/index.md" },
      { text: "闸口与箱号校验", link: "/docs/Backend/PortContainerOps/GateOps/index.md" },
      { text: "空重箱与滞箱费", link: "/docs/Backend/PortContainerOps/EmptyLaden/index.md" },
      { text: "岸桥作业序", link: "/docs/Backend/PortContainerOps/CraneSequence/index.md" },
      { text: "对账：净额陷阱", link: "/docs/Backend/PortContainerOps/Reconciliation/index.md" },
      { text: "实战：9 表 3 触发器的箱务账本", link: "/docs/Backend/PortContainerOps/Practice/index.md" },
      { text: "常见问题", link: "/docs/Backend/PortContainerOps/FAQ/index.md" },
      { text: "旧版栈 · LegacyTally（仅存量项目使用 · 已停止新增）", link: "/docs/Backend/PortContainerOps/LegacyTally/index.md" },
      { text: "当前主线 · ModernTOS", link: "/docs/Backend/PortContainerOps/ModernTOS/index.md" },
    ],
  },
];

// 加油站油品进销存与税控结算工程（七段链；四个完成升数与两代采集版本目录）
export const FuelStationOps = [
  {
    text: "加油站油品进销存与税控结算工程",
    link: "/docs/Backend/FuelStationOps/index.md",
    items: [
      { text: "总览：七段链与四个安静失败", link: "/docs/Backend/FuelStationOps/Overview/index.md" },
      { text: "温度、体积与换算", link: "/docs/Backend/FuelStationOps/Metering/index.md" },
      { text: "配送与卸油计量", link: "/docs/Backend/FuelStationOps/Replenishment/index.md" },
      { text: "罐存、死区与储存损耗", link: "/docs/Backend/FuelStationOps/Storage/index.md" },
      { text: "泵码、班次与换表", link: "/docs/Backend/FuelStationOps/Dispensing/index.md" },
      { text: "加油卡、支付渠道与挂账", link: "/docs/Backend/FuelStationOps/CardPayment/index.md" },
      { text: "税控、价税分离与申报", link: "/docs/Backend/FuelStationOps/TaxControl/index.md" },
      { text: "损耗归因与净额陷阱", link: "/docs/Backend/FuelStationOps/LossRecon/index.md" },
      { text: "实战：九表三触发器十二断言", link: "/docs/Backend/FuelStationOps/Practice/index.md" },
      { text: "常见问题与分诊", link: "/docs/Backend/FuelStationOps/FAQ/index.md" },
      { text: "旧版 · LegacyMechanical（人工检尺代 · 仅存量与故障兜底）", link: "/docs/Backend/FuelStationOps/LegacyMechanical/index.md" },
      { text: "当前主线 · ModernTelemetry（液位仪与电子泵码代）", link: "/docs/Backend/FuelStationOps/ModernTelemetry/index.md" },
    ],
  },
];
