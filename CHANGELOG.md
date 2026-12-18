# 修改日志

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。日期采用 `YYYY-MM-DD` 格式。

## 未发布

- 组合窗口支持增强指定扫描页，默认加强白底并保留彩色印章；可预览、调节强度并在保存前撤销。
- 对带特殊透明蒙版的图像采取保护措施，降低扫描印章等内容压缩后出现黑底的风险。
- 更新桌面界面，适配较小窗口；组合窗口支持最大化和最小化。
- 启动时加入 PDF 页面展开、聚合成图标的变形动画。
- 移除目标输入的 1 KB 限制。常规图像质量范围不足以达到目标时，继续搜索更低的分辨率和画质，最低可将所选图形缩至单像素；仍保留原生文字、未选内容及需要保护的透明图像。
- 更新目标无法达成时的提示：报告本次尝试的最小结果，并说明 PDF 结构与保留内容也占空间。

## 3.14.0 - 2026-09-18

### Immediate animated startup feedback

- Add a PyInstaller bootloader splash that appears during one-file extraction instead of leaving an unexplained blank interval. Its status text changes as bundled components are unpacked and it is centered on the active Windows monitor.
- Hand off directly to a frameless Qt animation with a pulsing halo, rotating arc, moving light bar and changing initialization status. Keep it visible until the main window is constructed and interactive, then reveal the workspace without a second blank gap.
- Keep spawned PDF workers and command-line self-tests from creating duplicate splash windows. Add deterministic splash-asset generation and `--startup-self-test` coverage for both the packaged early splash and live Qt animation. Make the standard build script use the tracked splash-enabled spec so later releases cannot silently lose early feedback.

### High-resolution graphics export

- Add checkbox-based format selection for every detected complete Figure and standalone PDF image. Users may choose SVG, PNG, PDF, or any combination; at least one format is required and only checked formats are written to a new, non-conflicting folder.
- Bind the export input list to the preview-card selection instead of exporting the complete scan result. Selecting N Figure/image cards now exports exactly N items; selecting none disables the action and is rejected again at task startup.
- Preserve native PDF paths in Figure SVG/PDF output and convert SVG text to vector outlines, so genuine vector plots remain sharp at any scale. Export Figure PNGs at up to 600 DPI. Mixed Figures retain their original vector and raster layers in SVG/PDF instead of flattening the entire Figure.
- Be explicit about bitmap limits: raster objects are embedded losslessly at their original pixel dimensions inside selected SVG/PDF containers and are never described as genuinely vectorized or AI-traced. A UTF-8 `manifest.json` records requested formats, preservation mode, source pages, dimensions and output files for every item.
- Run export in an isolated, cancellable process and stage the complete directory under parent ownership. Recheck the source before final installation, reject stale scans and directory collisions, and remove partial output after cancellation or failure. The source PDF is never modified.
- Add source and packaged `--graphics-export-self-test` coverage plus regression tests for exact selected-item export, empty-selection rejection, checkbox selection, per-format exclusivity, PDF vector/text retention, SVG validity, retained paths/images, exact bitmap dimensions, privacy-safe manifests, stale sources, cancellation and atomic installation. All 237 Python tests pass; the packaged Windows executable passes all seven startup, native-worker, workflow, merge, advanced/simple composer and graphics-export checks.

## 3.13.1 - 2026-09-07

### Fix drag-and-drop event delivery

- Explicitly enable drop acceptance on both simple-composer viewports. Previously the outer list accepted drops but the actual page area did not, so pages could be dragged without inserting or reordering on release. PDF file drops into the material pane were affected too.
- Send regression drag-enter, drag-move and drop events through Qt's viewport dispatch instead of calling handlers directly. Add mouse-press-to-drag initiation, single/multiple-page copy and move, cancellation, mode-switch/resize and rejection checks. The strengthened tests reproduce eight failures on the unfixed implementation.
- Update the packaged simple-composer check to exercise viewport dispatch for insertion and reordering, undo and original-page export. The earlier direct-handler tests did not cover this event-delivery failure.
- Keep the simple interface, advanced tools, source protection and existing accelerator unchanged.
- Verification: all 216 Python tests passed. The packaged Windows executable passed all five checks: native-worker discovery, whole-merge UI, advanced composer, viewport-dispatched simple composer and compression workflow (exit code 0).

## 3.13.0 - 2026-09-07

### Simple drag-and-drop composition

- Make the default composer a two-pane workspace: result pages on the left, material pages on the right. Drag source pages to a visible insertion gap; drag result pages to reorder them. Support multiple PDF materials through a compact selector.
- Keep only Add PDF, Save PDF and Advanced composition visible as buttons. Move the tree, groups, page ranges, insertion controls, source rechecking, output settings and whole-document queue into Advanced. Remove the separate whole-merge button from the main window.
- Share the exact composition plan, groups, page identities, bookmarks and undo history between modes. Preserve intentional repeated pages when reordering; cancelling save or the advanced whole-document queue keeps the plan intact.
- Add continuous, model-backed thumbnail lists with visible-page rendering, batched layout and drag-edge scrolling. Support Ctrl/Shift multi-selection, hover removal, Delete, undo/redo shortcuts, a context menu and double-click zoom without a visible editing toolbar.
- Retain original-page export, overwrite/source-state protection, isolated cancellable jobs and the existing compression handoff. No text editor is restored; the matched protocol-3 Rust/C++ accelerator is unchanged. No additional speedup is claimed.
- Add 31 simple-mode regression cases and `--simple-composer-self-test`, including actual drop handlers, multi-page moves, repeated-page identity, mode switching, whole-merge routing, save cancellation, overwrite protection, large-document scrolling and keyboard controls. Update both READMEs, the composition guide and the simple-mode screenshot.
- Verification: all 209 Python tests passed. The packaged Windows executable passed native-worker discovery, quick-merge UI, advanced composer, simple composer and the compression workflow checks (all exit code 0).

## 3.12.0 - 2026-09-07

### Three-column visual page composition

- Add a main-PDF/live-output preview pane on the left, a nested composition tree in the middle, and a searchable multi-PDF material library on the right. Material files can be added repeatedly without the quick merger's 100-file library cap.
- Select individual pages, Ctrl/Shift selections or typed page ranges. Drag pages from either side into the tree, insert before/after a page or inside a group, and drag whole material documents into branches.
- Support nested groups, group names, cross-branch moves, multi-node ordering, undo/redo, and omission from the new-document plan without deleting source files. Save non-empty groups as PDF bookmarks and show final page numbers alongside original-page provenance.
- Show paginated thumbnails and a live output-order preview; double-click pages for a zoomable original-page preview. Inspect material metadata in batches and keep thumbnail rendering and caches bounded.
- Preserve the quick whole-document queue as an optional entry point. The text editor remains removed; page assembly always produces a separate new PDF, optionally followed by compression.

### Preservation, isolation and verification

- Copy original PDF page content without rasterizing text. Preserve dimensions, rotation, ordinary annotations and supported editable form fields. Remap internal links to included pages, omit links to excluded pages, and target the first output occurrence when a source page is repeated.
- Use the matched Rust/C++ merger for compatible whole-document plans. Arbitrary page plans use an isolated form-aware PyMuPDF writer; the existing compression accelerator and protocol remain unchanged.
- Check source state before processing and final installation. Protect all loaded sources against overwrite; retain the tree when overwrite is declined. Cancel and clean up isolated inspection, rendering and writing jobs on closure.
- Route asynchronous GUI updates through explicit QObject receivers on the GUI thread, including quick-merge inspection. This fixes a callback-thread issue that could prevent thumbnail timers from starting.
- Limit each composition to 20,000 output pages, 12 levels, 4 GiB per source and 16 GiB across sources actually used. Document the library/preview bounds and link/bookmark/signature limitations.
- All 178 Python tests passed, including 64 new composition/model/UI cases, a 105-file material library and export from 101 sources. Add `--composer-self-test` for the real three-pane UI, background thumbnails, zoom preview, nested-tree export and bookmark/page order. Packaged checks also cover the existing native-worker, quick-merge UI and compression workflow tests.

## 3.11.0 - 2026-09-07

### Focused merge and compression workflow

- Remove the PDF text editor, automatic text-region editing, text insertion, font-matching controls and page deletion, together with their implementation and current guides. Keep Figure discovery, visual selection, preview and accelerated size reduction. Existing documents and historical releases are unaffected.
- Rebuild the merge queue with direct file drops, numbered entries, per-file page/size/folder information, total pages and bytes, and explicit duplicate/invalid/over-limit feedback. Double-click a source to open it in the default PDF reader.
- Move multiple selected entries as a group while preserving their relative order. Support Alt+Up/Down, Delete to remove from the queue, natural filename sorting, and undo for additions, removals, clearing and reordering. Queue removal never deletes source files.
- Suggest a non-conflicting output filename, allow direct filename/path editing, and retain the user's custom name when the list changes. Declining overwrite confirmation keeps the dialog and queue open.
- Make merge-only and merge-then-compress explicit choices. Preload the current workspace PDF when opening the merge dialog, without adding it to an explicit multi-file drop. Protect both source PDFs and the active workspace file against output overwrite.

### Reliability and verification

- Read basic merge metadata in a cancellable process under the desktop lifetime job. Show errors before starting, allow rechecking changed files, and retain the existing 100-file / 4 GiB-per-file / 16 GiB-total limits.
- Carry preflight source states into the isolated writer; reject sources that changed between inspection, confirmation and processing. Existing atomic installation and final cancellation/source checks remain in place.
- All 114 Python regression tests passed: 80 existing merge/compression/lifecycle tests and 34 new queue/preflight tests. Obsolete editor-only tests were removed with the editor.
- Add `--merge-ui-self-test` for source and packaged builds, covering actual background inspection, multi-selection ordering, undo and guarded merge output. Windows executable checks cover native discovery, merge UI and the existing merge/compression/preview/planner/cancellation workflow.
- The matched protocol-3 Rust/C++ accelerator is unchanged. This is a workflow simplification, not an additional compression-speed claim.

## 3.10.0 - 2026-09-07

### PDF text editing and page management

- Add a visual, region-based PDF editor with automatic paragraph/column separation and image-area detection. Replace text in a selected region or draw a box for new text.
- Match nearby text's font, size, color, alignment and line spacing. Reuse embedded fonts with sufficient glyph coverage; explicitly report local-family or Latin/CJK substitutions. Preserve supported replacement baselines and reject overflow instead of silently shrinking or clipping text.
- Preview the actual PDF typesetting before export. Reject neighboring-text/form collisions and unsafe text regions; retain backgrounds and restore links affected by text-only redaction.
- Delete or restore the current page, or manage multiple original page ranges. Retain source page numbering in the draft, support undo/redo across both text and page operations, and refuse deletion of every page.
- Save edited documents as separate PDFs, with an optional handoff to the existing accelerated compression workspace. Editing runs in cancellable isolated processes and uses the parent-owned final output installation checks.
- Protect signature-bearing PDFs and pages with existing redaction annotations. Explain the limits for scanned text, mixed styles, structured tables, complex scripts and geometric region detection.
- Raise the source dependency minimum to PyMuPDF 1.26. The existing matched protocol-3 Rust/C++ worker bundle is unchanged.

### Verification

- 135 Python regression tests passed, including text/background/link preservation, font reuse and fallback, rotated/cropped pages, page deletion and link-target remapping, stale sources, overflow, cancellation, undo/redo and real Qt worker lifecycle checks.
- Add `--editor-self-test` for the source and packaged application. It exercises the actual editor, spawned preview/writer, bilingual text insertion, page deletion and compression handoff.
- The Windows executable passed native-worker discovery, the existing workflow smoke test and the new editor smoke test, all with exit code 0.
- This is an editing/workflow release, not a new compression speedup claim.

## 3.9.1 - 2026-09-06

### Task completion and cancellation

- Desktop merge and compression workers now write inside a parent-owned temporary workspace. Only the parent installs the completed PDF, after checking source-file state, output size, and cancellation again. A cancelled or crashed child cannot replace an existing destination with a partial result.
- Give writers a three-second cooperative cancellation window, then stop the unresponsive process tree on Windows. A parent-owned Windows Job Object covers both the Python worker and its native descendants; the child waits for attachment before processing PDFs.
- Check cancellation and target size before the final output replacement, including the native Figure planner's final progress checkpoint.
- Detect ordinary source-file edits or replacement during scanning, between selection and compression, and before output installation. Ask the user to reload stale selections instead of applying old object numbers to a changed PDF.

### Preview and interface

- Render high-resolution previews in separate cancellable processes. Closing a preview stops its rendering job; opening the same Figure again reuses the existing preview window.
- Keep large preview PNGs in temporary files instead of passing them through the process message queue.
- Report scanner and thumbnail process-start failures and clean up processes that already started. Avoid duplicate thumbnail error messages after partial progress.
- Keep desktop progress monotonic and reserve 100% for successful final installation.

### Verification

- Add regressions for stale source selections, mid-operation edits, final-checkpoint cancellation, interrupted temporary writers, process-tree termination, preview closure/reuse, and worker startup failures.
- Extend the source/executable workflow smoke test to include high-resolution preview, the native Figure planner inside the desktop job, and cancellation immediately before output installation.
- Native protocol 3 and the matched Rust/C++ worker bundle remain compatible.
- All 80 Python regression tests passed. The 97.92 MiB / 48-page UI check loaded all 48 assets and thumbnails in 5.905 seconds, with a maximum measured event-loop gap of 34.02 ms. A separate scan cancellation check completed cleanly.
- The packaged Windows executable passed both native-worker discovery and the extended workflow smoke test.

## 3.9.0 - 2026-09-05

### Reliability and document preservation

- Preserve editable AcroForm fields when merging PDFs. Form-containing inputs automatically use the form-aware compatibility merger; the C++ backend also rejects unsupported forms instead of silently discarding fields.
- Correct ordinary link rectangles and internal destinations on rotated pages in native merges, and retain overlapping links with distinct targets.
- Validate already-small inputs before copying them to the destination. Invalid, empty, non-PDF, and password-protected inputs can no longer bypass PDF validation through the size shortcut.
- Fall back cleanly when the operating system cannot start the native worker or native navigation repair fails. Merge progress stays monotonic during fallback, and failed native handshakes close their subprocesses and pipes.
- Repeat native merge input-size limits in Python and C++ in addition to the Rust guard.

### Workflow and performance

- Run desktop compression in a separate spawned process, matching the merge workflow. Both writers share cooperative cancellation, crash reporting, and bounded shutdown after a terminal result.
- Avoid extracting image payloads when reading Figure captions, reuse image information already collected during Figure detection, and use compact native drawing records.
- On the fixed 97.92 MiB / 48-page fixture, median scanning time fell from 5.471 to 3.421 seconds (1.60× faster, about 37.5% less time) over three alternating runs per version, with identical asset records. Merge and six-page bitmap compression times were essentially unchanged.
- Attempt lossless optimization before scanning compression candidates. Do not parse explicitly unselected vector pages or collect explicitly unselected standalone images; preserve original xrefs while checking lossless output.
- Add a repeatable, alternating v3.8/v3.9 workflow benchmark with content and target-size gates. Results and measurement scope are recorded in `benchmarks/RESULTS.md`; the historical 17.889× compression improvement belongs to v3.5 versus v3.3.1, not this update.

### Verification

- Add regression coverage for the above data-preservation and failure paths, plus process isolation and cancellation.
- Add `--workflow-self-test` to verify guarded merging followed by compression in both source and frozen executable builds.
- All 63 Python regression tests and 5 Rust unit tests passed.
- The packaged Windows executable passed native-worker discovery and the spawned merge/lossless-compression smoke test.

## 3.8.0 - 2026-09-05

### Added

- Extend the guarded native-worker protocol to version 3 with a dedicated `merge` capability. PDF merging now runs through the Rust guard and C++17/MuPDF backend when the matching worker is available.
- Validate merge manifests, source identities, private-workspace placement, output names, source count, aggregate input size, and completed output independently in Python, Rust, and C++.
- Preserve page order, geometry, text, ordinary links, annotations, metadata, and adjusted bookmark destinations across the native merge path.

### Compatibility and performance

- Fall back automatically to the existing Python/PyMuPDF merger if the protocol-3 worker is missing, incompatible, fails request or protocol validation, or returns a mismatched page count. Cancellation remains cancellation rather than silently restarting work. Source files and pre-existing destinations remain untouched.
- Keep the merged result connected to the existing native Figure quality-ladder and global rate-distortion compression planner, including the measured **17.889×** compression result from v3.5.
- Native merging is a security and engine-integration upgrade, not a claimed merge-speed improvement. On the 97.92 MiB / 48-page split-file check, guarded native merging took 1.797 seconds versus 1.032 seconds for the direct PyMuPDF fallback; the extra 0.765 seconds comes from process isolation, hashing, and post-merge navigation repair.

### Testing

- Add guarded native merge coverage for Unicode paths, ordering, text, annotations, progress, workspace escape rejection, protocol discovery, and automatic fallback.
- All 51 Python regression tests and 5 Rust unit tests passed.

## 3.7.0 - 2026-09-05

### Added

- Merge up to 100 PDFs in a dedicated dialog, with multi-file selection, duplicate filtering, drag-to-reorder, move up/down, removal, and a configurable output path.
- Drop multiple PDFs onto the main window to open the merge workflow.
- Load the merged result directly into the existing visual compression workspace by default. Review Figures, set a size target, and save a separate compressed PDF; merge-only operation is also available.
- Preserve page order, text, geometry, ordinary page links, annotations, and detailed bookmark destinations, with page offsets adjusted for the combined document.

### Reliability

- Run PDF merging in an isolated background process with progress updates and cooperative cancellation.
- Validate the completed candidate before atomically installing it; cancelled or failed merges leave existing output and source files unchanged.
- Reject source-file overwrite, unreadable inputs, password-protected PDFs, and invalid file counts.
- Prevent overlapping file operations and wait for background tasks to finish cancelling before closing the window.

### Testing

- Added 15 regression cases covering order, bookmarks and links, metadata, page geometry, invalid inputs, cancellation at multiple stages, output preservation, dialog ordering, and the complete Qt merge-then-compress workflow.
- All 48 Python regression tests passed.

## 3.6.0 - 2026-09-04

### 安全

- 在高速 C++/MuPDF 后端前新增零第三方 crate 依赖的 Rust 安全守卫；Python 只启动守卫，守卫会在每次运行前核对编译期绑定的后端 EXE 与 MuPDF DLL SHA-256，阻止任一原生组件被单独替换。
- 使用 Windows Job Object 将守卫与后端限制在两个进程内，为每个进程设置默认 1,536 MiB 内存上限，并在守卫异常退出、超时或取消时终止后端，避免残留进程继续处理不可信 PDF。
- Python、Rust、C++ 三层统一校验任务 ID、页码、坐标、DPI、JPEG 质量、文件名和输出；限制工作区路径、PDF/清单/协议行/批次数量/单图像素与输出大小，并拒绝路径穿越、符号链接输出和不完整 JPEG。
- Rust 守卫启用 CFG、溢出检查、abort panic 与锁定的离线构建；C++ 后端启用 `/GS`、`/sdl`、CFG、ASLR、高熵 ASLR 和 DEP/NX。

### 兼容与测试

- 保留 v3.5 的 C++ 并行渲染和全局率失真规划器，安全守卫仅位于进程与协议边界；原生 worker 不可用时仍自动回退到 Python/MuPDF 路径。
- 新增后端篡改、清单路径穿越、越界请求、工作区逃逸、绕过守卫直启 C++ 与有界协议读取回归测试。
- 同机 A/B 基准中，未加守卫的 v3.5 路径为 16.790 秒，最终加固路径为 16.879 秒，总差异 0.53%；输出体积、PSNR、边缘相似度和原生文字均保持一致。
- 当前共 33 项 Python 回归测试和 4 项 Rust 单元测试全部通过。

## 3.5.0 - 2026-09-03

### 新增

- 新增全局率失真预算规划器：先为每张位图和 Figure 建立质量—体积阶梯，再在统一目标字节预算内选择兼顾公平性与视觉面积的最清晰组合。
- C++ worker 协议升级到 v2，新增 `LADDER` 批次；同一 Figure 只做一次最高 DPI 母版光栅化，相同 DPI 的 JPEG 变体共享缩放结果。
- 压缩结果与基准报告新增规划器启用状态、母版光栅化次数和编码变体数；桌面界面会标明“全局预算规划”。

### 性能

- 固定 `Automatica.pdf → 3.12 MiB` 完整基准为 9.501 秒，相对 v3.3.1 的 169.964 秒提升 17.889 倍，相对 v3.4.0 的 33.074 秒提升 3.481 倍。
- 19 张 Figure 仅执行 19 次母版光栅化，在一个原生批次内生成 266 个候选编码；完整 PDF 装配从 v3.4.0 基准的 27 次降为 2 次。
- 对不可能单靠独立位图达到目标的文档，使用严格下界提前跳过无效装配；本次输出距 3,271,557 字节目标仅 809 字节。

### 兼容与测试

- 原生 worker 缺失、协议不匹配、规划条件不满足或规划执行失败时，仍自动回退到 v3.4 的安全搜索路径。
- 新增质量阶梯母版复用、不同 DPI 尺寸、全局预算约束、公平质量下限、端到端规划压缩与文字保留回归测试；当前共 26 项测试全部通过。

## 3.4.0 - 2026-09-03

### 新增

- 新增独立 C++17 高速 Figure 渲染 worker，直接链接与 PyMuPDF 匹配的 MuPDF 原生库，并通过版本化协议向 Python 主引擎返回进度与结果。
- 原生 worker 使用最多 8 个长生命周期渲染线程；每个线程在整次精确定容搜索中只打开一次 PDF，Figure 任务并行渲染和 JPEG 编码。
- 桌面应用自动检测并使用原生 worker；二进制缺失、协议不匹配或执行异常时自动回退到原有 Python/MuPDF 路径。
- 原生任务支持安全取消，主程序结束时会关闭 worker，不留下后台进程或半成品输出。
- 打包流程除内置 worker 的桌面程序外，还会生成可单独分发的 Windows x64 worker 压缩包。

### 性能

- 移除 MuPDF 像素图在渲染与预览中的“先编码 PNG、再由 Pillow 解码”中转，直接读取原生像素缓冲区；透明图使用预乘 Alpha 正确转换，避免暗边和黑底回归。
- 为精确定容搜索加入 256 MiB 上限的 LRU 渲染缓存；相同 DPI、JPEG 质量与 Figure 区域不再重复渲染。
- 缩略图生成改为最多 4 个固定后台进程；每个进程只打开一次 PDF，并连续处理自己的 Figure 分区。
- 真实 `Automatica.pdf` 压缩到 3.12 MiB：169.964 秒降至 89.800 秒（1.893 倍），最终文件仍仅比目标小 83 字节。
- 启用 C++ worker 后，同一基准进一步降至 33.074 秒，相对原始版本提升 5.139 倍；结果比目标小 156 字节，PSNR 39.862 dB，原生文字完全保留，未检测到黑背景回归。
- 精确定容的质量档搜索改用带边界保护的体积插值，在保持最终微调能力的同时减少不必要的候选渲染。
- 97.92 MiB / 48 页压力文件：扫描与全部缩略图 7.547 秒，最大界面停顿 32.47 ms，主进程峰值内存 113.16 MiB。

### 测试

- 新增固定文件哈希、性能、内存、精确定容、PSNR、边缘相似度、原生文字一致性与黑背景检测的一键基准套件。
- 新增直接像素解码、单次 PDF 打开、Figure 渲染缓存、C++ 协议、持久会话、文字剔除、安全取消和工作进程上限回归测试；当前共 22 项测试全部通过。
- 验证 97.92 MiB 文件可在加载中安全取消，且不会残留资产或输出文件。

### 文档

- 修复 README 的 Star 曲线只显示 GitHub API 限制提示、无法呈现数据的问题。
- 改为读取 GitHub 官方 Stargazers API，并生成仓库内的自包含 SVG 曲线；同时提供可重复运行的更新脚本，避免依赖第三方图表服务。

## 3.3.1 - 2026-09-02

### 修复

- 左侧设置区与底部任务操作区改为独立布局；设置卡片可单独平滑滚动，压缩、取消和打开输出文件夹按钮始终固定在可视区域内。
- 修复最小窗口及 Windows 高 DPI 缩放下，左侧底部按钮显示不完整、看起来被右侧预览区遮挡的问题。
- 收窄并弱化侧栏滚动条，避免滚动条紧贴左右分栏边界造成遮挡错觉。

## 3.3.0 - 2026-09-02

### 界面

- 整体升级为商业级桌面应用视觉：全新品牌图标、玻璃感顶栏、隐私状态胶囊、渐变主操作按钮和更统一的圆角卡片体系。
- 左侧工作区改为清晰的三步操作流程，并加入动态任务状态灯、结构化结果反馈和安全提示卡片。
- Figure 区域加入分段筛选、卡片悬停光影、渐进淡入与惯性平滑滚动；高清预览和大型 PDF 加载保持温和动画反馈。
- 重新设计空状态与拖放入口，优化 1120–1400 像素窗口下的间距、字号和信息层级。

### 性能

- 97.92 MiB、48 页压力文件：扫描约 6.62 秒，扫描加全部缩略图约 8.86 秒，最大事件循环停顿约 41.16 ms，主进程峰值内存约 113.11 MiB，界面持续响应。
- 新增视觉效果保持轻量，Figure 扫描、缩略图和压缩仍在隔离后台任务中执行。

### 文档

- GitHub 默认主页改为英文，并保留可从页面顶部切换的完整简体中文 README。
- 操作演示说明同步提供英文与简体中文版本。
- 项目定位调整为日常 PDF 提交大小限制下的最小损失压缩，并明确介绍按图片选择处理的工作流。
- 增加 PowerPoint 矢量图可能出现黑色背景的已知限制，以及取消勾选该 Figure、保留原始内容的规避方法。
- 使用定制的双语 SVG 信息图替换 README 中的基础 Mermaid 工作原理图，清晰展示已勾选内容的优化路径与未勾选内容的原样保留路径。
- README 截图、GIF 和高清操作视频更新为 v3.3.0 商业化界面。

## 3.2.0 - 2026-09-01

### 新增

- 大文件读取卡片显示实时用时、界面响应状态和“停止读取”按钮。
- 新增 `tools/stress_test.py`，可生成高熵位图与密集矢量混合 PDF，并测量扫描时间、缩略图时间、事件循环最大停顿和峰值内存。
- 高清 Figure 预览生成期间显示呼吸纸张动画，不再留下无反馈的空白区域。
- README 嵌入基于真实 97.92 MiB PDF 录制的完整操作演示，并提供高清 MP4 与演示 PDF 下载。
- 新增 `tools/record_demo.py`，只捕获 Qt 应用窗口，能够复现“读取、预览、放大、选择、定容、输出”的演示流程。
- PDF 资产扫描支持逐页安全取消，取消后不生成或修改任何文件。

### 性能

- Figure 扫描与缩略图渲染移入独立子进程，避免复杂页面长时间占用 GUI 进程的 Python GIL。
- 预览卡片按每批 4 张渐进铺开，不再一次性创建全部控件。
- 缩略图直接使用 MuPDF 像素并编码为轻量 JPEG，移除“大 PNG 编码后立即解码缩小”的重复工作。
- 97.92 MB、48 页、每页 90 条矢量路径的压力文件：48 个 Figure 全部识别，扫描约 6.89 秒，扫描加缩略图约 9.24 秒，最大事件循环停顿约 125.81 ms，主进程峰值内存约 189.55 MB。
- 真实 12.25 MB PDF：识别 33 个图形，总加载约 2.63 秒，最大停顿约 43.25 ms。

## 3.1.0 - 2026-09-01

### 新增

- PDF 读取期间显示真实逐页进度与当前分析阶段。
- 主预览区加入 60 FPS 呼吸光晕、旋转轨道和自然错速的小光点动画。
- 加入会淡入淡出的友好提示文案，以及分析完成后的柔和列表过渡。

### 改进

- PDF 扫描、缩略图生成与界面事件循环完全分离，加载大型论文时窗口保持响应。
- 加载失败后自动恢复文件选择、进度条和操作状态。
- 为资产扫描进度增加单调性回归测试。

## 3.0.0 - 2026-08-31

### 新增

- 将桌面界面从 Tkinter 迁移至 Qt 6，采用接近 macOS 的浅色圆角卡片设计。
- 主界面双列 Figure 缩略图、平滑滚动、渐显动画和拖放 PDF。
- 约 240 DPI 高清全景预览，支持滚轮缩放、拖动、适应窗口与 100% 查看。
- 高 DPI 屏幕适配、动画进度条、完成 Toast 和单文件 EXE 构建。

### 修复

- 修复只读源文件在“直接复制”路径下导致输出文件仍为只读的问题。

## 2.6.0 - 2026-08-31

- 将 Figure 缩略图直接放入主界面，减少空白区域和多窗口切换。
- 每张预览卡片显示类型、名称、原 PDF 占用空间与放大入口。
- 扫描和缩略图生成转入后台，修复复杂科研论文读取时界面卡死的问题。

## 2.5.0 - 2026-08-31

- 引入 400 级质量搜索、Figure DPI 微调、单 Figure 1 DPI 分配与独立位图分辨率微调。
- 解决目标体积在相邻质量档之间大幅跳跃的问题，可精确生成接近 3.12 MiB 的结果。
- 调整为接近 PowerPoint 导出的高分辨率、适度 JPEG 压缩策略，优先保护图内小字符和细线。

## 2.4.0 - 2026-08-31

- 显示每个独立位图的实际 PDF 流占用。
- 为包含矢量指令、Form XObject 和位图的完整 Figure 提供空间占用估算。
- 选择摘要显示已选图形的估算总量，帮助优先处理占用最大的内容。

## 2.3.0 - 2026-08-31

- 根据图注识别完整论文 Figure，将内部位图、矢量线条、箭头和标签视为一个项目。
- 用户可按 Figure 预览和勾选，不再需要按页码指定排除项。
- 未勾选的 Figure 与正文保持原始 PDF 内容。

## 2.2.0 - 2026-08-31

- Figure 替代图统一转换为白底 RGB JPEG，不包含 Alpha 与软蒙版。
- 修复 `color pixmap must not have an alpha channel` 错误。
- 修复透明矢量图在部分阅读器中显示黑色背景的问题。

## 2.1.0 - 2026-08-31

- 支持位图和用户选择的矢量图形压缩。
- 增加图形排除与预览选择机制。
- 保留正文文字搜索、复制、链接、书签、表单与批注结构。

## 2.0.0 - 2026-08-31

- 停止整页栅格化，只降低 PDF 内图像和选中图形的清晰度。
- 保持页面文字、公式和未选中内容的原始清晰度。

## 1.0.0 - 2026-08-31

- 首个带界面的 Windows PDF 定容压缩原型。
- 支持选择 PDF、输入目标 MB/KB 和选择输出位置。
