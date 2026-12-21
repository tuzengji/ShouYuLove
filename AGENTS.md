# 以手予爱主站维护

## 当前运行状态（2026-12-21）

- **首页留言板（2026-12-12 上线，`20261212T083151Z-astra-home`；同日 `20261212T085125Z-astra-home` 按用户要求去掉输入框里的横线和「发布后所有人都能看到。」这句话，输入框是一张白纸，下面那行只在有提示时出字，不要加回来；`20261212T085941Z-astra-home` 按用户要求把名字一栏的提示语改为「昵称，可不填写～」）**：按用户要求在首页加了一个反馈意见的留言区。页眉和页尾各有一个「留言」文字入口，离开首屏后右下角浮出「留言」按钮（到页尾收起），点开是浮在页面上的一张便签（手机上从底边升起、接近满屏）：谁都可以写，昵称不填就显示「匿名」，发布后立刻对所有人可见，没有审核。只加在首页，作品集没有。
  - **页面**：`scripts/build_home.py` 的 `FEEDBACK`、`FEEDBACK_SAYS` 与 `feedback_board()`；样式 `styles/feedback.css`，脚本 `scripts/feedback.js`，按钮上的对话泡和关闭的叉由 `scripts/sketch.py` 的 `note_svg()`、`cross_svg()` 画出。便签上会出现的每一句话都放在 `FEEDBACK`、`FEEDBACK_SAYS` 里并写进标记，脚本里不放文案，否则裁字体时数不到这些字。留言正文、名字和输入框用系统字体：别人写的字裁过的字体子集盖不全，混排会花。便签和按钮是墨线圈出的暖白纸，右下垫一块错版的暖黄（`#ffeaa6`，和置顶作品那块荧光笔同色）。
  - **后台**：`deploy/feedback/server.py`（Python 标准库加 SQLite，没有依赖），线上在 `/opt/shouyulove-feedback/server.py`，由 `shouyulove-feedback.service` 运行（专用账号 `shouyulove-feedback`，`127.0.0.1:8770`，归 `system-shouyulove.slice`），库在 `/var/lib/shouyulove-feedback/feedback.sqlite`，已加进每天 03:40 的快照前热备（第 10 份库）。Nginx 片段 `/etc/nginx/snippets/shouyulove-feedback.conf` 只开一条 `= /__syl/feedback`，由首页片段 `shouyulove-home.conf` 引入。更新后台：把 `deploy/feedback/` 传到服务器，运行其中的 `python3 -B install.py`（不改 Nginx 的引入关系，不重载 Nginx）。
  - **防刷**：只收本站页面发来的 JSON（核对 `Origin` 与 `Content-Type`），正文最多 500 字、名字最多 20 字；同一来源 10 分钟 3 条、一天 12 条，全站一小时 60 条、一天 300 条，同一来源的重复内容不收。不存网络地址，只存它的带密钥哈希（限流和成批隐藏用）。留言只当文字显示，不当标记。
  - **管理（只能登录服务器做）**：`shouyulove-feedback`（列出最近的留言和编号）、`shouyulove-feedback list --all`（含已隐藏的）、`hide <编号>`、`show <编号>`、`hide-writer <编号>`（隐藏同一来源的全部留言）、`delete <编号>`（彻底删除）。没有网页上的管理入口，也没有新留言提醒。
  - **本机预览与测试**：`python3 -B deploy/feedback/server.py serve --db <临时库> --port 8771 --origin http://127.0.0.1:8040`，再 `python3 -B serve.py --directory output/home-preview --port 8040 --feedback 8771`。测试 `tests/test_feedback.py`（后台）与 `tests/test_build_home.py`（页面挂钩与文案）。
- **当前线上版本**：`20261221T060254Z-astra-home`（上一版本 `20261221T054614Z-astra-home`，1,385 个运行文件、34 条页面路由、5 个相对链接、2 条外部跳转 `/where-to-study` 与 `/where-to-study/` → `https://39.96.206.228/`，共 `222,260,719` 字节；2026-12-12 首页加了留言板，见上一条）。2026-12-12 晚按用户要求新增作品「思贤牌」（抽卡练手语，设计者黄雨琦，`https://shouyulove.cn/sixiancard/`，本机 `手语游戏/思贤牌/`），排在「手语游戏」的完美一餐之后；图标是新画的三张扇形手语牌（`project-logos/20261212-sixiancard/`，已登记 `ICON_SETS` 并用 `icon_riso.py` 印出套印图）。它是旧风格运行时冻结之后加的作品，没有 `/projects/sixiancard/` 详情页，`legacy_pages.py` 遇到没有旧详情页的作品会跳过。2026-12-11 按用户要求把「完美一餐」的标题改为「完美一餐 & 几个菜啊」（线上控制台已是两款游戏二合一；先改成「完美一餐和几个菜啊」，用户随即要求把「和」换成 `&`，两边各留一个空格，与「指间趣游 SignPlay」的中英混排一致）：原稿标题与 `build_content.py` 里 `identifiers` 的键一起改，作品标识仍是 `perfectmenu`，地址、图标、简介不变；旧风格的 `/projects/perfectmenu/` 详情页只同步分类名和简介，标题仍是「完美一餐」。服务器上被替换掉的中间版本和最旧的已按保留规则删除，版本保留情况见运维记录。2026-12-11 按用户要求把「手语游戏」里的游戏手册「指间趣游」置顶（原稿里挪到该分类第一位），并在首页和作品集都给它垫一块底。这块底改过三版，用户的意见依次是：浅灰绿圆角框「太深了，浅一点」「作品集里面也要同步」「背景可以不用规则的形状，设计得优美漂亮一点」；换成浅灰绿手剪纸片后又说「不要绿色的，换一个开朗点的颜色，这个图案设计得也不好」。现在是荧光笔来回涂出的一块暖黄色：`scripts/sketch.py` 的 `marker_svg()` 用固定种子生成一笔粗线左右来回的笔迹（横、竖两种，对应图标在左和图标在上），两侧留着笔触毛边、最后一笔没涂到头，暖黄（`#ffeaa6`）下面用浅珊瑚色（`#ffcfc4`）错版再印一遍，在右下露出一道边，右上角三道墨线小光芒；进入视野时两种颜色先后一笔笔涂出来，悬停或手机滚到屏幕中央时轻轻歪一下，系统开启「减少动态效果」时直接显示。登记在 `build_home.py` 的 `FEATURED`，样式在 `styles/next.css` 的 `.tile--featured`、`.tile-scrap`、`.scrap*`（竖向那块的切换在 `styles/home.css`）。它比作品大一圈但不占位，图标和文字仍与同排对齐，整块画都在自己的框里，手机上不会撑出横向滚动。这是单个作品的底，不是分区底色，下面「分区底色」一条仍然有效；不要改回绿色、规则的圆角框或纸片加排线的做法。首屏「以手予爱」、英文字标与身份说明三行字号按约 5 : 2 : 1 设置（电脑端 98、43、19px，手机 390 宽度 55、24、16px），用户认为原先大小悬殊不协调。首页与作品集已换成二维手绘风的轻量页面，见下方「构建、发布与日常维护规则」第一条。完整变更脉络见 [当前运维状态](docs/operations-current.md)。
- 首页与作品集共 28 项，顺序为核心创意 8、手语游戏 13、心创组 3、其他作品 4。完整列表见[作品集维护说明](docs/portfolio-maintenance.md)。
  - 2026-12-19 在「核心创意」的「手小语」前加入「手语分社族谱」（朱星晔，`/tree/#year`）。保留定位到「历届骨干」的片段和子站访问限制。图标原稿在 `project-logos/20261219-tree/`。奶家麻将移回「手语游戏」，紧接「故事接龙」，保留王宁静的署名。
  - 2026-12-18 在「思贤牌」后新增「故事接龙」（黄雨琦，`/storychain/`），图标原稿放在 `project-logos/20261218-storychain/`。奶家麻将移至「其他作品」末尾，原稿中设置 `作品集署名：显示`。
  - `build_home.py --site` 从同一份原稿生成首页、作品集、`portfolio/projects.json` 点击目录及 `content-source.md`。旧详情页用项目标识更新分类，保留旧版图标、字体和脚本供已打开的页面使用。
  - 「心创组内部使用」分区包含「接锅」「手语分社统一通行证」「心创云盘」，三张卡片左侧图标统一与文字垂直居中对齐。
  - **多按钮入口机制**：绑定原稿条目可在「地址：」后追加两行及以上 `入口：[名称](地址)`，并在 `scripts/build_content.py` 的 `ENTRY_ICONS` 登记小图标。作品集生成不可整卡点击的 `.portfolio-card`，由各 `.portfolio-action` 按钮取代简介展示在标题与署名之间（仍带 `data-project` 计入作品集点击统计）；首页由独立脚本 `scripts/project_entries.js`（线上 `/assets/project-entries.syl-v1-1-five-games.js`，样式 `styles/project-entries.css`，版本常量 `PROJECT_ENTRIES_VERSION`）在渲染后做同样替换；原稿简介保留供作品详情页使用。当前支持多按钮的项目为「手语分社统一通行证」（通行证主页 `/auth/`、接入与配置中心 `/auth/dev`）、「炸飞机」（主持人端 `/bombplane/host/`、玩家端 `/bombplane/player/`）与「水果炸弹」（主持人端 `/fruitbomb/host/`、玩家端 `/fruitbomb/player/`）。
- **当前资源版本**：
  - 主站品牌图标 `BRAND_VERSION = syl-v1-1-giving-heart`（`project-logos/20261012-主站-把爱递给你/shouyulove.svg`）；
  - 图像 `RUNTIME_VERSION`、字体 `FONT_VERSION`（中文完整覆盖 625 字）、基础样式与引导脚本 `MODULE_VERSION`、数据桥 `BRIDGE_VERSION` 与作品集场景 `PORTFOLIO_SCENE_VERSION` 均为 `syl-v1-1-shitingshuo`；
  - 首页多入口脚本 `PROJECT_ENTRIES_VERSION = syl-v1-1-five-games`、首页定制样式 `STYLE_VERSION = syl-v1-1-sign-games`；
  - 旧页 Nuxt 模块 `CHUNK_VERSION = syl-v1-1-origin`。全部共享资源由主站同域提供，`origin-asset-manifest.json` 由运行白名单生成，历史模块仅供旧缓存使用。

## 服务器与基础设施边界

- **唯一维护入口**：`ssh shouyulove-aliyun` → `root@101.37.209.227`（ECS `i-bp1hi3u3w5p3vg4owfl0`）。**禁止**使用北大知道的 `yanyuan-calendar`（`121.43.143.226`）发布或维护以手予爱项目。
- **已退役兼容清理边界**：
  - 腾讯轻量服务器 `49.232.193.175` 已于 2026-10-28 重装为纯净 Ubuntu 22.04.5，旧 SignTrace `28018` 回源、旧年终总结 `28042` 会话分流及全部 `280xx` 迁移隧道均已移除，不得恢复任何腾讯旧机兼容配置。
  - 阿里云上的旧 PKUKnow vhost 已退役（HTTP 410、拒绝 TLS 握手、无代理），不得恢复旧反代；本站仍复用现有 SSH 身份、共用 ACME 账户和 `certbot.timer`，不得误删。
- **子站独立运行边界**：主站发布只管理 `/var/www/shouyulove-home`（版本目录 `/var/www/shouyulove-home-releases/`），不接管同机独立维护的子站：
  - 手小语：纯静态站 `/var/www/shouyulove-showcase`（`core: 核心创意/手小语/site/`，片段 `/etc/nginx/snippets/shouxiaoyu.conf`）；
  - 指间趣游：`/var/www/shouyulove-signplay` + `signplay-bank.service`（`8765`）；
  - 飞手传书：`/opt/flyinghands/current` + `flyinghands.service`（`8766`）；
  - 手语分社统一通行证：`/opt/shouyulove-auth/current` + `shouyulove-auth.service`（`8767`）；
  - 心创云盘：`/opt/shouyulove-drive/current` + `shouyulove-drive.service`（`8768`）+ `shouyulove-drive-fb.service`（`8769`），共享存储池 `/srv/drive`（`100 GB`）；
  - 以手寻语（`signtrace.service` `8018`）、传情会意（`shouyu-game.service` `8019`）、接锅（`jieguo.service` `8040`）、手语文化节、骨干年终总结（`8042`）均纳入 `system-shouyulove.slice`（加上首页留言板 `shouyulove-feedback.service` `8770`，共 12 个活跃单元）；
  - 分社手语词典 `/dict`：经本机 `18080/18081` 直连 CLab，配合 `shouyulove-dict-guard` 独立签名会话限流（见 [词典访问保护](docs/dictionary-campus-access.md)）。
- **资源与证书**。主站发布直接使用 `runtime-manifest.json`。`assets.shouyulove.cn` 已停用，原 OSS 静态文件已备份并清空。发布无需 CDN 或单独续签资源域名证书，见[迁移记录](docs/cdn-oss.md)。根域与 `www` 继续由 `certbot.timer` 自动续期。
- **私有访问与点击统计**：HTML 页面响应自动统计（同域全覆盖，无需登记路径名单，含 `/where-to-study/` 外部 302 入口与 `/drive/files/` 路径脱敏）及 `tuzengji.com` 隔离统计、`portfolio_clicks` 作品集跳转统计统一由 `shouyulove-stats.service` 采集，测试请求须带 `User-Agent: ShouYuLove-QA` 以免污染真实数据。详见 [后台统计说明](docs/private-statistics.md)。

## 构建、发布与日常维护规则

- **首页与作品集由 `scripts/build_home.py` 生成（2026-11-27 起）**：首页 `/` 与作品集 `/portfolio/` 已改为轻量的二维手绘风页面，各是一个内联样式和脚本的 HTML 文件，不再加载 Astra/WebGL 运行时。
  - **构建顺序**：`python3 -B scripts/build_home.py` 生成本地预览 `output/home-preview/`（用 `python3 -B serve.py --directory output/home-preview --port 8040` 查看，HTML 不缓存）；`python3 -B scripts/build_home.py --site` 写入仓库根目录的 `index.html` 与 `portfolio/index.html`，并把两页及其字体、图标登记进 `runtime-manifest.json` 与 `origin-asset-manifest.json`。`scripts/build_content.py` 仍负责 `/the-studio/` 与 `/projects/<id>/` 等旧页面，它产出的首页和作品集不再使用；任何重建或增量更新之后，必须最后运行一次 `build_home.py --site`，否则会把旧版首页和作品集重新发布上线。
  - **新增作品**：先改绑定原稿，在 `project-logos/` 放入透明底主图标 PNG（矢量图标同时放同名 SVG），并在 `build_home.py` 的 `ICON_SETS` 登记所在目录（未登记时默认取 `20261012-柔和彩色/`），然后运行一次 `python3 -B scripts/icon_riso.py` 印出套印主图，否则构建会报错提示；多入口作品的小图标仍登记在 `build_content.py` 的 `ENTRY_ICONS`。
  - **源文件**：页面结构 `scripts/build_home.py`，旧页面同步 `scripts/legacy_pages.py`，手绘插画 `scripts/sketch.py`（按主站标识原稿生成手、爱心、蜡笔圈等线稿，固定随机种子），作品图标 `scripts/icon_riso.py`（方案对比 `scripts/logo_options.py`，标识重画 `scripts/icon_style.py`），样式 `styles/next.css`、`styles/home.css`、`styles/works.css`、`styles/feedback.css`（首页留言板），脚本 `scripts/next.js`、`scripts/home.js`、`scripts/works.js`、`scripts/feedback.js`，测试 `tests/test_build_home.py`。
  - **作品图标（套印，2026-11-27 起）**：用户要求「彻底重构」图标，并从墨线、套印、印章、彩铅、剪纸五种方案（`scripts/logo_options.py` 生成对比页 `output/home-preview/logo-options/`）中选定套印。`scripts/icon_riso.py` 从设计者矢量原稿生成两版：线条版用暖白填充加深墨绿细线，颜色版调得更鲜亮、向右下错开并以正片叠底叠在线条版上，带油墨颗粒；只有图片的四枚（小爱、手小语、手语文化节、奶家麻将）保留原图，只在右下方垫一层同色系的错版底印。错版叠色和颗粒要靠浏览器渲染，所以由该脚本用 Chromium 印成 1024px 透明 PNG，连同 SVG 存进 `project-logos/20261127-套印/`，构建只读这些 PNG。新增或修改图标后先运行 `python3 -B scripts/icon_riso.py`，否则构建会报错提示。按钮里的小图标在构建时直接内联套印 SVG（线条略粗）。图标不再垫剪纸底衬，直接印在暖白底上；旧详情页的方形图同样改为暖白底加套印图标。标签页图标、桌面图标与分享图用简化套印 `icon_riso.tab()`（用户要求「只保留错版、不加颗粒」）：线条加粗、错位加大，主站标识由 `icon_riso.py` 印成 `project-logos/20261127-套印/shouyulove-tab.png`，`legacy_pages.brand()` 读取它；8 个子站的标签页图标也用 `tab()` 从各自调亮前的原稿生成（明细见 [当前运维状态](docs/operations-current.md)）。`scripts/icon_style.py` 只剩 `RECOLOUR`（以手寻语的浅色掌心）与 `brighten` 供套印调用，`project-logos/20261127-同色描边/` 是上一套图标，页面已不再使用。
  - **上一套图标（调亮加同色描边，已被套印取代）**：矢量图标不再使用原稿的 13px 深墨绿粗描边，原稿偏灰的颜色也被调亮（用户先后指出「颜色非常黑」「上色偏暗，想明亮一点，整个网页充满活力」）。`scripts/icon_style.py` 保留原图形，`brighten` 按 `BRIGHT = 1.3` 提高饱和度并略提亮度，再把每块颜色的描边换成它自己深一号的颜色，线宽收到原来的 0.62 倍，输出到 `project-logos/20261127-同色描边/`（SVG 与 1024px 透明 PNG）；按钮里的小图标在构建时同样处理。只有图片没有矢量稿的图标（小爱同学的物资小屋、2026 手语文化节）保持原图。原稿目录不改动；`RECOLOUR` 可为单个作品替换颜色（以手寻语的掌心按用户要求改为浅肤色）。主站标识也按同样方式重画，用于标签页图标、桌面图标与分享图；各子站的标签页图标同步换成调亮加同色描边的版本（见 [当前运维状态](docs/operations-current.md)）。
  - **旧页面同步（`scripts/legacy_pages.py`）**：`build_home.py --site` 最后会顺带处理仍是旧运行时的 `/projects/<id>/` 与 `/the-studio/`：把作品方形图换成新图标垫剪纸、暖白底的版本（`shouyulove/<id>-square.<内容哈希>.png`），把标签页图标、桌面图标、分享图和网页清单换成重画后的主站标识（`shouyulove/favicon.<内容哈希>.png` 等），按原稿更新分类名与一句话简介，并重写页面数据脚本（`local-bridge.<内容哈希>.js`）。旧页面的字体与文字图集只覆盖既有用字，新简介若用到图集里没有的字，构建前须换个说法或重建图集。重复运行结果不变。
  - **首页首屏**只预载 `HeroSans`、`HeroSong`、`HeroLatin` 三份小字库。正文与作品集共用 `Syl*` 字库。滚动爱心按原曲线每 4 像素采样，曲线变化时才重算。页面中段停稳后停止逐帧写入，离屏手掌和未点亮的图标不轮播笔触。静止爱心留给无脚本和减少动态效果的模式。
  - **图标缓存**由 `scripts/home_icons.py` 维护，输出 160、224、320 像素 WebP。主图、编码代码、Pillow 和 WebP 版本及成品哈希匹配时复用文件。正式索引 `project-logos/20261127-套印/webp-index.json` 随图标提交，预览索引 `output/home-icon-index.json` 只留本机。发布时同步两页 HTML 和对应的 `.gz`，见[部署说明](deploy/README.md)。
  - **字体**：标题思源宋体中粗、正文思源黑体、西文字标 Cormorant Garamond 斜体，均为 SIL OFL 1.1 开源字体。原文件放在 `output/font-source/`（不进 Git，下载地址见 `build_home.py` 的 `FONTS`），构建时按两页实际用字裁剪并固定字重，输出 `/assets/next-<字体>.<内容哈希>.woff2`；文案变化后文件名随之变化，旧文件保留在白名单内。作品图标输出 `/assets/next-icon-<作品>.<内容哈希>.webp`。
  - **保留的挂钩**：作品集仍带 `main#portfolio`、`.portfolio-link[data-project]`（点击统计）、`#syl-home-shortcut` 与 `/assets/home-shortcut.<MODULE_VERSION>.js`、`/assets/portfolio-clicks.<PORTFOLIO_CLICKS_VERSION>.js`，访问统计与手机「添加到桌面」不受影响。
  - **分区与图标尺寸**：首页依次为核心创意、手语游戏、心创组、其他作品，每类单独一节（用户要求心创组放第三位，不和其他作品并排）；作品集顺序按原稿「展示顺序」。两页所有作品图标同一尺寸（首页宽屏 104px、作品集宽屏 84px、手机 72px），分类只决定每行三个还是四个。作品集顶部分类导航为目录式：宋体分类名、斜体数量，当前分类下画一笔豆沙色线（用户认为原来的圆角框按钮「太 AI 太普通」）。
  - **图片类图标**：小爱同学、文化节、手小语与奶家麻将用图片。奶家麻将按用户要求把用户提供的奶麻角色图印在一张麻将牌上（`project-logos/20261127-naimahjong-tile/`，底座 `tile.svg`，合成脚本 `make_icon.py`）。手小语按用户要求改用它网站自己的头像，裁成圆形透明图存于 `project-logos/20261127-shouxiaoyu-avatar/`。
  - **分区底色**：手语游戏与其他分类一样用暖白底，不再垫浅桃色托盘（用户要求「跟其他的保持一致」）；随后「边界」一节也按用户要求去掉浅黄底。两页所有分区现在都是同一种暖白底，托盘样式与 `--palm-soft`、`--butter` 变量已删除，不要再给分区垫底色。
  - **作品集页面**：四个分类大标题下不显示分类说明（首页保留），各作品的一句话简介照常显示；作品之间不画分隔线，只靠留白分开，分类标题到第一排作品留出较大间距（电脑端约 75px、手机 40px）；页头「心创组作品集」与身份说明的字号比例约 4 : 1（电脑端 74、18.5px），与首页首屏一样收拢。
  - **手机端动效**：触屏没有悬停，`scripts/next.js` 让滚动经过屏幕中央的那一个作品自动播放悬停动效（蜡笔圈、小爱心、荧光笔），首页与作品集都适用；`scripts/home.js` 让两只手在触屏上缓慢漂浮，首屏那只手随滚动略有视差。电脑端仍只在鼠标悬停时触发，系统开启「减少动态效果」时都不启用。用户认为电脑端「非常炫酷」而手机端「比较平常」，因此加了这两项。
  - **视觉约定**：暖白底、二维手绘插画、宋体与黑体，不用三维渲染、渐变光晕、大面积深色块和手写字体；电脑端的短句放得下就排成一行。
  - **旧页面**：`/the-studio/` 与 `/projects/<id>/` 仍是旧版三维页面并保留在运行白名单内，新版首页和作品集不再链接它们；它们的图标、分类名与简介由 `legacy_pages.py` 保持同步。`tests/project_navigation.js`、`tests/home_shortcut.js`、`tests/portfolio_scene.js` 针对旧版首页和作品集编写，对这两页已不适用。
- 用中文交流；先看 Git 状态、README 与 [作品集维护说明](docs/portfolio-maintenance.md)。2026-12-03 起本机工作树的 HEAD 已对齐 `origin/main`，可以直接在本机提交推送，但只 `git add` 具体文件，不要 `git add -A`（工作区里有大量被忽略的本地资产）。`主站版本归档/` 已按用户要求于同日删除，`build_content.py` 的完整重建因此无法运行，旧页面只靠 `legacy_pages.py` 增量同步。
- `/the-studio/` 与 `/projects/<id>/` 仍采用 Astra/Nuxt、GSAP、WebGL 的已导出运行时；不要恢复已退出的旧 garden/esbuild 工程。
- **正文文本源**：以 `.content-source-path` 指向的 `/Users/wishingcat/ObsidianNotes/AI Study/爱心社/心创组主站-以手予爱.md` 为唯一正文源；修改文字、成员、作品介绍、署名、链接和 `入口：` 行时，先修改该原稿再构建或同步，`content-source.md` 为公开副本。「其他作品」默认隐藏作品集署名，单独开启署名的条目通过 `作品集署名：显示` 控制；核心创意与心创组内部使用保持显示署名。
- **运行白名单与缓存**：以 `runtime-manifest.json` 保存精确运行白名单，使用 `scripts/runtime_snapshot.py` 校验或导出，发布与同步均逐个核对文件 SHA-256 及 5 个相对符号链接（`assets`、`webgl`、`sounds`、`images`、`lotties`）。版本化公共资源使用一年 `immutable` 缓存（内容变化必须更换对应版本常量），HTML 与 payload 使用 `no-cache`。保留上一版 `immutable` 模块地址，防止已打开页面延迟请求 404。
- **仅修改说明文档时**：提交并推送经审查的文档，同步至服务器私有维护目录 `/opt/shouyulove-maintenance/`，核对线上运行清单未变；说明和验收记录不进入公共运行白名单，不重建或重启网站。
- **字体与加载体验**：
  - 以下两条针对仍在使用旧运行时的 `/the-studio/` 与 `/projects/<id>/`。首屏字体定义只保留在 `scripts/build_content.py` 生成的共用首屏字体 CSS 中，通过 `stable_font_rules` 清除重复定义；改动字体后检查冷加载、刷新和三维背景就绪前后的字体渲染及文字位置一致。新增中文用字须更新字体子集与 MSDF 图集并升级 `FONT_VERSION`。
  - 旧页面保留 0–100 加载界面。三维资源最多同时下载两路，页面隐藏时暂停新增请求，返回后续载。详见[后台资源加载](docs/background-loading.md)。
- **回归与验收**使用 `python3 -B -m unittest discover -s tests -v`。运行本地预览后，用 `python3 -B tests/check_home_browser.py --origin http://127.0.0.1:8040` 检查首页和作品集的 1440、390、320 像素视口。该脚本需要 Playwright，可通过 `--chromium` 指定浏览器。它模拟留言接口，关闭自己创建的浏览器。上线后把 `--origin` 换成 `https://shouyulove.cn` 再测。
- **新项目联动要求**：在工作区部署任何新项目时，同一任务必须同步加入主站首页与作品集 `/portfolio/`，完成主站仓库推送、服务器部署及两处入口打开验收。研究稿、账户、会话、部署凭据与内部数据严禁进入公开仓库或静态目录。
