# 校园奶茶店数据库 v2.0
第 10 至 13 周 · 数据库编程与事务处理。袁远冬、陆乐天、罗金浩。仓库维护人袁远冬。

## 运行应用
Windows、SQL Server 2025 Express、ODBC Driver 18、Python 3.14。数据库使用 Windows 身份验证，初始化账号需要建库权限，观察阻塞和读取 system_health 需要实例诊断权限。默认实例为 `.\SQLEXPRESS`。打开 SQL Server 服务后，双击项目根的“启动第三阶段.bat”。首次启动从上阶段脚本新建演示库，生成本机凭据；以后启动复用同一副本。访问启动窗口显示的本机地址。管理员 admin、店员 clerk、会员 customer、散客 guest 的随机密码见启动时提示的本地 accounts.json。

在仓库根运行下列命令；在提交包中先进入“代码”目录。手工初始化可指定服务器、数据库或独立的配置文件。销售示例日期为 2026-10-01 至 2026-10-04。
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r stage3/requirements.txt
.\.venv\Scripts\python -m stage3.tools.install --database MilkTeaShopV20_MyDemo
.\.venv\Scripts\python -m stage3
```
真实升级次序为第一阶段建表、样例、菜单和视图 → 第二阶段 migration.sql 与 application.sql、应用角色 → 第三阶段 schema、function、procedure、order_transaction、restock_transaction、trigger、recursive_query、web_access。安装器在一个事务内安装 v2.0，并写入 SchemaVersion。安装器遇到已有同名库或配置会中止；另取新名即可从头复现。历史成交单价和各商品的原始库存取自 v1.0 基线。

## 页面演示
1. 会员保存两杯珍珠奶茶的草稿。此时库存保持原值。店员确认订单，展开明细查看报价 6 元、减免 5%、成交单价 5.70 元、两杯实收 11.40 元。
2. 管理员进入“库存查询”。建议量由数据库函数计算；盘点表填写实盘后的绝对数量，数据库加锁后求差并登记原因。在“模拟补货入库”填入单号、商品和数量，先登记待入库单，再点击确认入库。页面支持单品录单，SQL 过程和 API 也支持多商品明细。
3. 店员或管理员在“销售统计”选起止日期并查询。历史四天实收 86 元、售出 15 杯、完成 6 单。未售商品在分商品销售明细中无记录。旧版不带查询参数的销售 API 继续保留完整菜单的统计结果。

## 对象和事务
| 文件（stage3/sql） | 入口与职责 |
|---|---|
| schema.sql | 扩展明细成交快照和订单实收；建立库存审计、补货头行和分类树。 |
| function.sql | fn_RestockQty 计算补货缺口；fn_SalesSummary 是可从 SELECT 调用的内联表值函数；fn_DiscountRate 和 fn_DealPrice 计算减免比例及逐杯成交价。 |
| procedure.sql | usp_SalesStats 返回订单汇总与商品明细两个结果集；usp_AdjustStock 校验商品、员工、原因与变动量；usp_CountStock 接受盘点绝对数。 |
| trigger.sql | tr_InventoryAudit 通过 inserted/deleted 记录新增、变化和删除；tr_OrderComplete 按订单与商品校验并执行唯一一次条件扣库，支持一条语句完成多单。 |
| order_transaction.sql | usp_CompleteOrder 锁住草稿、汇总金额、计算并保存折扣和成交价，更新状态时触发扣库；任一异常撤回整单。原 Web 的 usp_OrderAction('submit') 转调此入口。 |
| restock_transaction.sql | usp_CreateReceipt 建待入库单及明细；usp_Receive 锁定单头，按商品编号增库存，最后写入库时间、经办员工与 RECEIVED 状态。已入库单再次调用会被拒绝。 |
| window_query.sql、recursive_query.sql | 并列销量名次、按日累计、最近三笔移动平均；usp_CategoryTree 输出分类、父级、深度、路径。 |
| call_examples.sql、concurrency/ | SSMS 单步调用、A/B 实验、观察与清理脚本。 |
| web_access.sql | v1.0 角色和订单动作接入 v2.0；顾客保存草稿、店员确认、管理员补货。 |

单独 EXEC 时由过程提交事务。Web 调用和第 13 周分步实验已有外层事务，只有最外层提交才持久化；下层失败会回滚整笔业务。订单与补货均按商品编号升序逐键写入。订单聚合同款饮品的多行需求，库存更新使用余额条件。人工调整、入库和扣减均由审计触发器随事务记录。

## 重放业务和并发实验
从仓库根或包内“代码”执行。专用库名须以 MilkTeaShopV20 开头、以 _Test 结尾。复现仅在该测试副本使用 S3- 前缀单据及 D001、D002；初始化和清理会重置这两款饮品的测试数据。演示库使用自己的连接和密码。下列命令在全新的测试库上可连续执行。
```powershell
.\.venv\Scripts\python -m stage3.tools.install --database MilkTeaShopV20_Replay_Test --env-file stage3/private/replay.env
.\.venv\Scripts\python -m stage3.tools.verify --database MilkTeaShopV20_Replay_Test
.\.venv\Scripts\python -m stage3.tools.concurrency --database MilkTeaShopV20_Replay_Test
.\.venv\Scripts\python -m stage3.tools.deadlock_graph --database MilkTeaShopV20_Replay_Test
.\.venv\Scripts\python -m pip install playwright==1.56.0
.\.venv\Scripts\python -m stage3.tools.browser --env-file stage3/private/replay.env
```
浏览器验收使用本机 Microsoft Edge。结果默认写到 stage3/result，也可传 `--out` 指定新目录。业务测试按“初始值、调用、预期、实际、结束状态”保存正反例。死锁图导出需紧接并发测试，按本次时间、数据库和 SPID 从 system_health 匹配；XDL 可用 SSMS 打开。

## 手工双窗口步骤
每轮先在专用库执行 concurrency/init.sql，使 P=D001 珍珠奶茶 10 杯、Q=D002 满杯百香果 8 杯，并建立测试订单和待入库单。A、B 各打开同名前缀的脚本，分别执行开头的 @@SPID 批次，再依下表交替选择 STEP 批次执行。遇等待时保留当前请求，切换到另一窗口；观察窗口中把 observe.sql 的 @A、@B 改为本轮 SPID。锁表中将 Inventory 的 KEY 哈希与 P、Q 对照。每轮结束先在 A、B 各执行 cleanup.sql 第一批，再由一个窗口执行第二批。
| 脚本前缀 | 步骤与观察 |
|---|---|
| write_commit、write_rollback | A1 先完成 P×2 并持有外层事务；B1 尝试入库 5 杯并等待，观察后 A2 提交或回滚。最终分别为 13、15。 |
| dirty、committed | A1 将 P 入库至 15 并保留事务。脏读 B1 得 15，A2 回滚后 B2 得 10；已提交读在本次 RCSI 关闭条件下等 A2，读到 10。 |
| nonrepeat、repeatable | A1 首读 10；B1 入库 5。已提交读 A2 得 15；可重复读 B1 等待 A2，A2 仍读 10，随后 B 提交。 |
| deadlock | A1 扣 P、B1 补 Q；A2 请求 Q 并等待，观察后执行 B2 请求 P。B 设置低死锁优先级，收到 1205；A 两项提交，B 两项回滚。 |
| ordered | A1 扣 P；B1 改为先 P 后 Q，等待；A2 扣 Q 并提交，B1 继续并完成。 |
| oversell | A1 完成第一张 P×6 单；B1 尝试完成另一张 P×6 单。A2 提交后 B 返回库存不足，第二张单保留草稿，库存 4。 |

仓库 stage3/result 保存验证记录、原始死锁图与页面截图，stage3/report 保存阶段报告。提交包按“代码、结果、阶段报告”分目录，并附 AI 使用记录与组内分工。
