"""Palavras a ignorar na análise temática (português, inglês, chinês, árabe e jargão académico)."""

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

PORTUGUESE = set("""
a à ao aos aquela aquelas aquele aqueles aquilo as às até com como contra da das de dela delas dele
deles depois do dos e é ela elas ele eles em entre era eram essa essas esse esses esta está estão
estas estava estavam este estes eu foi foram há isso isto já la lhe lhes mais mas me mesmo meu
minha muito na não nas nem no nos nós num numa nuns numas o os ou para pela pelas pelo pelos por
qual quando que quem se sem ser será seu seus si sido só sob sobre sua suas também te tem têm
tendo ter teu toda todas todo todos tu um uma umas uns vos você vocês ainda assim bem cada onde
pode podem porque pois quanto quer seja sejam sendo ser sido tal tanto tão outra outras outro
outros fazer feito forma bem através além apenas durante segundo sobre desta deste destes destas
dessa desse nesta neste nessa nesse estudo estudos análise resultados trabalho artigo partir
""".split())

ACADEMIC = set("""
et al fig figure figures table tables doi http https www org com pp vol volume issue journal
university universidade abstract resumo introduction introdução conclusion conclusions conclusão
method methods methodology results discussion paper article study studies research data analysis
using used use based approach new different case cases section author authors copyright license
licence elsevier springer wiley taylor francis published received accepted available online
pdf preprint ieee acm press proceedings conference editor eds ed review reviews keywords
also however therefore thus may might can could would should one two three first second
non pre per vs ie eg
""".split())

# Já separadas por palavras (ver writing.segment); as de um só carater nem chegam a contar.
CHINESE = set("""
一个 一些 一种 一定 一方 一方面 一是 二是 三是 不同 不是 不仅 不能 与其 为了 也是 之间 之一 以及 以来 以下 以上 他们
她们 它们 我们 你们 自己 但是 然而 因此 因为 所以 由于 如果 如何 虽然 尽管 而且 并且 或者 还是 只有 只是 可以 可能 能够
应该 应当 必须 需要 需 没有 这个 这些 这种 这样 那些 那个 其中 其他 其它 其 之 进行 通过 对于 关于 根据 按照 基于 作为
成为 具有 存在 得到 提出 提供 包括 主要 重要 相关 有关 方面 问题 情况 过程 方式 方法 目前 当前 已经 正在 同时 此外 另外
首先 其次 再次 最后 第一 第二 第三 总之 例如 比如 所谓 什么 怎样 怎么 哪些 任何 所有 各种 各个 每个 许多 很多 更多 较为
非常 十分 更加 越来越 本文 本研究 研究 分析 结果 表明 显示 认为 指出 探讨 讨论 结论 摘要 关键词 关键字 参考文献 引言 作者
作者简介 单位 大学 学院 教授 博士 硕士 研究生 副教授 出版社 学报 杂志 期刊 收稿 收稿日期 日期 基金 基金项目 项目 课题 文章 编号
中图 分类号 文献 标识码 文献标识码 通讯作者 图表 数据 来源 我国 中国 实现 推动 促进 加强 提升 提高 发展 影响 作用 以为 从而
某种 即 则 并 等等 之中 之后 之前 以后 以前 来说 而言 视为 无法 往往 尤其 特别 尚未 仍然 依然 既有 鉴于 随着
""".split())

# Na forma que writing.segment devolve: sem vogais, com ي em vez de ی (que muitos PDFs usam também por ى).
ARABIC = set("""
من الي إلي علي في عن مع هذا هذه ذلك تلك هؤلاء اولئك أولئك الذي التي الذين اللذين اللتين اللاتي اللواتي ما ماذا لماذا كيف متي اين أين
هو هي هم هن نحن انا أنا انت أنت انه أنه انها أنها إنه إنها انهم أنهم إن ان أن كان كانت كانوا يكون تكون يكن تكن ليس ليست لم لن
لا قد لقد فقد حيث حين حينما عندما عند بعد قبل بين خلال منذ حتي ثم أو او أم بل لكن ولكن غير كل بعض جميع كما كذلك ايضا أيضا
أي اي أية إذا اذا إذ لأن لان لأنه فإن فان وإن وأن وان بأن بان له لها لهم به بها بهم فيه فيها فيهم منه منها منهم عنه عنها عليه عليها
عليهم إليه إليها اليه اليها لدي نحو حول دون ضمن تحت فوق امام أمام وراء مثل سوي إلا الا هنا هناك هكذا وهو وهي وهم وهذا وهذه وذلك
وكان وكانت وقد ولا ولم ومن وفي وعلي والي وإلي ومع وما فهو فهي فلا فقط جدا أكثر اكثر أقل الأول الاول الثاني الثالث أول اول أخري اخري
اخر آخر الآخر الأخري الاخري يمكن تم يتم يجب أصبح أما اما إما كلما بما مما فيما بينما بينهما ذات وغيرها وغير عبر وفق وفقا
الدراسة دراسة البحث بحث الباحث الباحثة الباحثون النتائج نتائج المنهج الملخص ملخص المستخلص المقدمة مقدمة الخاتمة خاتمة المراجع
المصادر الكلمات المفتاحية جامعة الجامعة كلية قسم مجلة المجلة العدد المجلد الصفحة صفحة جدول الجدول شكل الشكل نشر دار الطبعة ترجمة
أستاذ استاذ الدكتور تحليل خلاله خلالها يعد تعد يعتبر تعتبر بشكل عام خاصة
إلى الى على حتى لدى متى سوى أخرى اخرى الأخرى الاخرى مدى وعلى وإلى
""".split())

# O scikit-learn compara depois de pôr tudo em minúsculas e exige que cada palavra dê uma só ficha.
STOP_WORDS = sorted(set(ENGLISH_STOP_WORDS) | PORTUGUESE | ACADEMIC | CHINESE | ARABIC)
