"""Palavras a ignorar na análise temática (português, inglês e jargão académico)."""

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

STOP_WORDS = sorted(set(ENGLISH_STOP_WORDS) | PORTUGUESE | ACADEMIC)
