# 示例：Marketing Photo Media Library（节选）

真实拆分文档的节选，保留 MR 01、03、05、06、10、16 以及 Launch blockers、Explicitly deferred，用于校准粒度、语气和细节密度。"……"处为删减内容；绝对路径已改为仓库相对路径。

---

结论：建议拆为 9 个 Batch、16 个 Merge Request。每个 MR 只处理一个可独立理解、审阅和验证的职责。

## Batch 1: Freeze product and implementation decisions
MR count: 1

### MR 01 — Record blocking decisions
branch: feature/Marketing-Photo-Media-Lib-MR01

Files:
- docs/features/marketing-media-library.md

What to change:
写入 MR 关系图、任务相关的参考和规范流程性要求。

Recommended dependencies

```text
Batch 1
  ├─→ Batch 2 ─→ Batch 3
  └─→ Batch 4

Batches 2 + 4 ─→ Batch 5
Batch 5 ─→ Batch 6
Batch 6 ─→ Batches 7 and 8 in parallel
Batches 3 + 7 + 8 ─→ Batch 9
```

Production launch:

```text
Batch 9 complete
+ historical backfill executed
+ manual sample review passed
```

Batch 3 和 Batch 5 可以在 Batch 2、4 完成后并行开发，但上线必须等待两者都完成。

Locked scope
以下内容在整个实施期间保持不变：
- 只开发照片功能；视频页面只增加共享导航。
- 工作人员访问照片库、查询图片、打开原图统一复用 canAccessOriginalPostImage 的角色规则；以现有函数判断结果为准。不符合规则的用户不能访问照片库及其 API。
- Local Bloom、主题、搜索三种模式互斥。
- 主题和搜索必须使用 post_media，不能实时遍历所有 Quill contents。
- 缩略图、详情图、原图分开加载。
- 不开发组合筛选、公开图库、视觉搜索、通用灯箱或额外前缀索引。
- ……

主要参考：
- [现有媒体库规格](docs/features/marketing-media-library.md)
- [posts.api.ts](src/lib/posts/posts.api.ts)
- [imageHandler.ts](src/lib/components/editor/imageHandler.ts)
- [视频页面](src/routes/engage/videos/+page.svelte)

记录各项决策的选择结果、日期和原因；具体要求分别见负责实施的 MR，不设置技术负责人或产品 owner 的确认、审批环节。

记录 replace_post_media 的路径数量上限和单路径长度上限，以及两者的具体数值、单位和取值依据。数量上限依据历史文章图片数量分布及合理编辑需求；长度上限依据现有上传路径、历史路径样本与存储限制。数量按去重前的输入元素数校验，避免大量重复值绕过上限；长度明确以字符数还是字节数计算，并保证 SQL 与 TypeScript 一致。检查历史数据兼容性，不能未经样本验证就任意设限；MR 02 实施前冻结数值。

Keep as-is:
- 已锁定的权限角色。
- 三种互斥模式。
- post_media 和历史回填要求。

Done when:
- 每个选项都有明确结论。
- 不再由开发者通过共享视频查询隐式决定文章可见性。
- 各项决策已写入规格，相关实现与验收标准一致。

## Batch 2: Establish the image index foundation
MR count: 2

……（MR 02 — Create the post_media schema 略）

### MR 03 — Add shared post-image extraction
branch: feature/Marketing-Photo-Media-Lib-MR03

Files:
- src/lib/posts/postMedia.ts
- tests/unit/posts/postMedia.test.ts

What to change:
- 从 image_url 提取封面路径。
- 从已清理的 Quill Delta 中提取所有 insert.image。
- 统一将 Supabase 完整 URL 转换为存储桶相对路径；去掉查询参数。
- MR 02 的 SQL/RPC 中也存在封面路径规范化逻辑；两边保持相同的受信任来源、存储桶识别、相对路径、查询参数及无效输入处理规则，共用一组测试样本验证输出。不要求 SQL 调用 TypeScript。修改任一侧规则时同步更新另一侧和一致性测试。
- 去重封面和正文中的相同路径。
- 对空值、无效 Delta、外部 URL 和重复图片定义明确行为。

Done when:
- 单元测试覆盖封面、正文、多图、重复图、空内容、无效 Delta 和完整 Supabase URL。
- 保存流程与回填脚本能够复用同一函数。
- 不在提取函数中读取数据库或 Storage。

## Batch 3: Keep the image index complete
MR count: 2

……（MR 04 — Synchronize post_media on post writes 略）

### MR 05 — Add the historical backfill command
branch: feature/Marketing-Photo-Media-Lib-MR05

Files:
- scripts/backfill-post-media.ts
- package.json
- docs/features/marketing-media-library.md

What to change:
- 分批读取历史文章，复用 MR 03 的提取函数。
- 使用 service role，仅在服务端运行；回填直接写 post_media 表，保留共享路径提取、去重、安全重跑与失败记录要求。
- 提供 --dry-run。
- 支持安全重跑，不能制造重复记录。
- 输出读取文章数、索引图片数、跳过数和失败数。
- 写明迁移后、上线前的执行顺序。

Done when:
- dry run 能报告预计处理量。
- 重复运行结果稳定。
- 抽样文章的封面和正文图片均能在索引中找到。
- 回填不依赖开发者手工解析 Delta。

## Batch 4: Centralize access control and API contracts
MR count: 2

### MR 06 — Create one reusable photo-library permission rule
branch: feature/Marketing-Photo-Media-Lib-MR06

Files:
- src/lib/user/permissions.ts 或 src/lib/marketing/mediaLibraryAccess.ts
- src/lib/components/editor/imageHandler.ts
- tests/unit/user/permissions.test.ts

What to change:
- 将工作人员原图权限整理为纯函数。允许：media、admin、grants、profiles.globalteam === true。
- imageHandler.ts 继续导出现有接口，避免破坏当前调用方。
- 页面、查询 API、导航和打开原图使用同一权限来源。
- 数据库侧的工作人员角色判断与 canAccessOriginalPostImage 的 TypeScript 判断语义一致。此读取角色规则与 replace_post_media 的所有者写入校验分别测试，不将工作人员读取权限解释为替换他人文章索引的权限。

Done when:
- 四类允许身份和普通用户均有单元测试。
- 不存在页面与 API 使用不同角色列表的情况。
- 现有文章原图功能行为不变。

……（MR 07 — Define the photo-query contract and protected transport 略；Batch 5 的 MR 08、09 略）

## Batch 6: Build the protected photos page
MR count: 2

### MR 10 — Add the page gate and mutually exclusive controls
branch: feature/Marketing-Photo-Media-Lib-MR10

Files:
- src/routes/engage/photos/+page.server.ts
- src/routes/engage/photos/+error.svelte（新增，权限错误提示）
- src/routes/engage/photos/+page.svelte

What to change:
- 创建独立 /engage/photos 页面，在 +page.server.ts 验证工作人员权限。
- 未授权访问返回 403，同目录 +error.svelte 复用现有 Modal 提示无权限；错误界面不能触发图片查询。
- 添加 Local Bloom、主题、搜索三种模式入口。Local Bloom 复用现有 placename 数据；主题值复用现有文章主题。
- 模式切换时清除另外两个筛选值。
- 页面首次打开不自动查询，等待用户选择模式。

Done when:
- 直接输入 URL 也无法绕过权限。
- 任何时刻最多只有一个有效模式。
- 切换分会、主题或搜索时旧条件被清除。
- 页面不会在没有有效模式时发出无意义查询。

……（MR 11 至 MR 15 略）

## Batch 9: End-to-end verification and launch gate
MR count: 1

### MR 16 — Verify permissions, completeness and loading behavior
branch: feature/Marketing-Photo-Media-Lib-MR16

Files:
- tests/e2e/marketing-photo-library.spec.ts
- 必要的 query/cache unit tests
- docs/features/marketing-media-library.md

What to change:
自动验证：
- 未授权页面访问返回 403，不读取媒体数据；未授权 API 请求被拒绝。
- media、admin、grants、globalteam 分别可进入照片库、查询图片并打开原图；缓存命中也不能绕过权限。
- 三种模式互斥；主题和搜索分页；Local Bloom 当前路径与旧路径；封面和正文图片去重。
- SQL 与 TypeScript 角色判断使用同一组身份样本，结果一致；RPC 所有者写入权限按独立契约验证。
- 三类缓存的实际 TTL 落在允许范围；refresh=1 跳过并重写当前 key；刷新失败不缓存不完整结果。
- ……

发布检查清单：
1. 应用 post_media migration。
2. 执行 backfill dry run。
3. 执行正式 backfill。
4. 比对文章数、索引数和失败数。

人工抽查：
- 5 篇有封面和正文图的历史文章
- 2 个不同规模的 Local Bloom
- 当前哈希路径和旧版路径
- 1 个无结果主题、1 个无结果搜索

浏览器 Network 检查：
- 首屏外缩略图不提前加载；详情图只在打开灯箱后加载；原图只在点击后打开。
- 在限速网络与禁用缓存条件下记录实际传输字节、图片请求数和失败恢复；再开启缓存重复测量，提供去除凭据的 HAR 证据。

Done when:
- npm run check 通过。
- 相关 unit tests 和 E2E tests 通过。
- 历史回填成功且失败记录已处理。
- 样本图片复核完成，结果与发现的问题已记录并处理。
- 所有需求文档中的验收标准都有对应证据。

## Launch blockers
以下任一项未完成时不能发布：
- 文章可见性规则尚未确定。
- 页面或 API 只有前端隐藏，没有服务端权限检查。
- post_media 尚未完成历史回填。
- 主题/搜索只返回封面图片。
- Local Bloom 只支持一种存储路径。
- Storage 单目录只读取前 100 条。
- 大型分会一次挂载所有图片。
- 网格阶段请求详情图或原图。
- 照片导航对未授权用户可见。
- ……

## Explicitly deferred
以下内容不进入上述 16 个 MR：
- 新增或重做视频功能。
- 统一媒体查询引擎。
- 通用共享灯箱。
- 组合筛选。
- 视觉或反向图片搜索。
- 公开照片库。
- ……
