from copy import deepcopy
from docx import Document
from docx.shared import Inches, Pt, Twips
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

SRC = r"C:\Users\jiant_503xppx\Documents\ソフトウェア工学期末課題\36714152.docx"
OUT = r"C:\Users\jiant_503xppx\Documents\ソフトウェア工学期末課題\36714152_brushedup.docx"

doc = Document(SRC)

def set_font(run, size=9, bold=False, color=None):
    run.font.name = 'ＭＳ ゴシック'
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), 'ＭＳ ゴシック')
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = color

def add_link(p, text, url, size=8.5):
    h = OxmlElement('w:hyperlink')
    h.set(qn('r:id'), p.part.relate_to(url, 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink', True))
    r = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    color = OxmlElement('w:color'); color.set(qn('w:val'), '0563C1'); rPr.append(color)
    u = OxmlElement('w:u'); u.set(qn('w:val'), 'single'); rPr.append(u)
    sz = OxmlElement('w:sz'); sz.set(qn('w:val'), str(int(size * 2))); rPr.append(sz)
    east = OxmlElement('w:rFonts'); east.set(qn('w:eastAsia'), 'ＭＳ ゴシック'); rPr.append(east)
    r.append(rPr); t = OxmlElement('w:t'); t.text = text; r.append(t); h.append(r); p._p.append(h)

def clear(p):
    p._p.clear_content()

def add_text(p, text, size=8.5, bold=False):
    r = p.add_run(text); set_font(r, size, bold); return r

def set_cell(cell, value, size=7.4, bold=False, link=None):
    cell.text = ''
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    if link:
        add_link(p, value, link, size)
    else:
        for i, part in enumerate(value.split('\n')):
            if i: p.add_run().add_break()
            add_text(p, part, size, bold)

def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), fill); tcPr.append(shd)

def cell_margin(cell, top=45, start=55, bottom=45, end=55):
    tc = cell._tc; tcPr = tc.get_or_add_tcPr(); mar = tcPr.first_child_found_in('w:tcMar')
    if mar is None: mar = OxmlElement('w:tcMar'); tcPr.append(mar)
    for side, v in [('top',top),('start',start),('bottom',bottom),('end',end)]:
        x = mar.find(qn('w:' + side))
        if x is None: x = OxmlElement('w:' + side); mar.append(x)
        x.set(qn('w:w'), str(v)); x.set(qn('w:type'), 'dxa')

def set_width(cell, inches):
    tcPr = cell._tc.get_or_add_tcPr(); w = tcPr.find(qn('w:tcW'))
    if w is None: w = OxmlElement('w:tcW'); tcPr.append(w)
    w.set(qn('w:w'), str(int(inches * 1440))); w.set(qn('w:type'), 'dxa')

def make_table(anchor, rows, widths, font=7.4, links=None):
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = 'Table Grid'
    trPr = table.rows[0]._tr.get_or_add_trPr()
    hdr = OxmlElement('w:tblHeader'); hdr.set(qn('w:val'), 'true'); trPr.append(hdr)
    for ri, row in enumerate(rows):
        for ci, value in enumerate(row):
            c = table.cell(ri, ci)
            set_width(c, widths[ci]); cell_margin(c)
            set_cell(c, value, font, ri == 0 or ci == 0, links.get((ri,ci)) if links else None)
            if ri == 0:
                shade(c, '5B9BD5')
                for run in c.paragraphs[0].runs: run.font.color.rgb = None
                c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif ci == 0:
                shade(c, 'D9E7F5')
                c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    anchor._p.addnext(table._tbl)
    return table

def paragraph_with(text):
    for p in doc.paragraphs:
        if p.text.strip() == text: return p
    raise ValueError(text)

def remove_drawings():
    for p in list(doc.paragraphs):
        if p._p.xpath('.//w:drawing'):
            p._element.getparent().remove(p._element)

# Editable replacements for the three image tables.
q1 = [
 ['分類','SIer（元請け）','IT系企業（内製）','非IT系企業（外部委託）'],
 ['企業名','株式会社NTTデータグループ\n／株式会社NTTデータ','サイボウズ株式会社','トヨタ自動車株式会社'],
 ['企業情報・出典','NTTデータ公式サイト「プロフィール」\n（2026年7月20日閲覧）','サイボウズ公式サイト「事業案内」\n（2026年7月20日閲覧）','トヨタ自動車「IT・情報システム」\n（2026年7月20日閲覧）'],
 ['業界・業種','情報通信業（システムインテグレーション）','情報通信業（ソフトウェア・SaaS開発）','製造業（自動車）'],
 ['開発・内製・発注・利用システム','・コンサルティングからシステムづくり、運用までを世界70か国以上で提供\n・金融機関向け勘定系システム\n・官公庁の行政システム\n・製造業向け基幹システム','・1997年の創業以来グループウェア事業を一貫して展開\n・主力製品：kintone、サイボウズ Office、Garoon、メールワイズ\n・kintoneはノーコード・ローコードで業務アプリを開発できるプラットフォーム','・クルマの開発・生産・販売に必要なシステムの企画・開発・運用\n・生産管理システム\n・販売基幹システム（ai21）\n・コネクティッドサービス基盤'],
 ['主な顧客層','・BtoB（法人向け）が中心\n・公共、金融、製造、通信など幅広い法人分野','・BtoB（法人向け）が中心\n・中小企業から大企業まで、業務効率化やテレワーク対応を目的に導入する企業が多い','・内製（社内向け）の側面が強い\n・最終的な受益者は販売店・ディーラーおよびエンドユーザーである消費者'],
 ['システム開発の立場','・元請けとして顧客企業から直接受注し、設計から開発・保守までを一括で担う\n・一部工程は子会社・協力会社へ再委託することもある','・内製（自社サービスの企画・開発・販売・運用を自社で一貫して行う）\n・導入支援や連携開発の一部はパートナー企業と協業する','・発注者（企画・要件定義は自社で行い、設計・実装・保守の多くを情報子会社やSIerへ委託）\n・情報子会社を統合し、企画から構築・導入・運用までを一貫して担う体制を構築'],
 ['必要とされる職種・スキルセット','・ITコンサルタント\n・PM／PMO\n・SE\n・クラウド・AI基盤の技術者\n・業界知識と大規模プロジェクトのマネジメント能力','・プロダクト開発を担うソフトウェアエンジニア\n・UI／UXデザイナー\n・カスタマーサクセス\n・自社サービスを継続的に改善するアジャイル開発の経験','・情報システム部門の企画・PM人材（社内）\n・委託先では販売管理・基幹システムに精通したSE・PG\n・自動車業界特有の業務知識']]
q1links={(2,1):'https://www.nttdata.com/jp/ja/about-us/profile/',(2,2):'https://cybozu.co.jp/company/business/',(2,3):'https://www.toyota-recruit.com/career/project/course/information_system/'}

q4 = [
 ['区分','上流工程（コンサル・要件定義）','下流工程（実装・テスト・UI改善）'],
 ['情報の出典','NTTデータ東海新卒採用サイト「インターンシップレポート」\n（株式会社NTTデータ東海、2026年7月20日閲覧）','DeNA採用サイト「サマーインターンシップ」\n（株式会社ディー・エヌ・エー、2026年7月20日閲覧）'],
 ['企業名・プログラム名','NTTデータ東海新卒向けインターンシップ（1day・5days）','DeNAサマーインターンシップ「プロダクト開発コース」'],
 ['業務内容の具体例','・1day：要件定義をグループワークで体験\n・5days：営業・PM・SEに分かれてプロジェクトを実施。顧客ヒアリング、開発コスト見積もり、仕様書・画面作成、一連の開発工程を3回繰り返し体験','・4人チームで既存アプリを改善\n・サーバサイド、クライアントに分担して開発・実装\n・テストを中心に実施。現場エンジニアと開発する就業型インターンを実施'],
 ['実施期間','・1日・5日間','・プロダクト開発コース：3日間・就業型：数週間以上'],
 ['参加に必要なスキルセット','・プログラミング経験は不要\n・IT業界への関心\n・コミュニケーション能力\n・情報系以外も参加可能','・一定以上のプログラミング能力・コーディングテスト合格\n・チーム開発経験・論理的思考力'],
 ['得られるスキルセット','・要件定義の進め方・顧客ヒアリングの方法\n・仕様書作成の流れ・営業・PM・SEの役割理解','・既存コードの読解・改善能力・実装・テストの実践経験\n・クライアント／サーバー開発の役割分担\n・チーム開発の進め方'],
 ['授業内容との関連','・授業の「要件定義」と直接対応。見積もり・契約工程の理解に役立つ\n・上流工程全体の流れを体験できる','・授業の「実装・テスト」と直接対応。下流工程を実践的に体験できる\n・アジャイル開発やチーム協働の学習内容と関連する']]
q4links={(1,1):'https://www.nttdata-tokai.co.jp/fresh/information/internship/',(1,2):'https://dena.ai/recruit/internship/'}

q5 = [
 ['試験区分・出典','問題の概要','授業内容との関連','難易度の所感'],
 ['プロジェクトマネージャ試験（PM）\n令和6年度秋期 午後I 問3\n「プロジェクト計画の修整（テーラリング）」','銀行システム開発を題材に、変更管理やプロジェクト計画のテーラリングを行う能力を問う。','ウォーターフォール・アジャイル開発、プロジェクトマネジメント、テーラリングと関連。','概念は理解できたが、実務を想定した記述問題は難しかった。'],
 ['ITサービスマネージャ試験（SM）\n令和6年度春期 午後I 問3\n「コンテナ型仮想環境における運用管理」','コンテナ環境の導入・運用管理に関する知識と判断力を問う。','Dockerなどのコンテナ技術、保守・運用管理と関連。','コンテナの基礎は理解しやすいが、運用管理の実務的な内容は難しかった。'],
 ['ITストラテジスト試験（ST）\n令和7年度春期 午後I 問1\n「スタートアップ×動画解析×ネットワークカメラ」','新規サービスの企画・市場分析などIT戦略立案能力を問う。','要件定義、顧客ニーズ分析、ステークホルダー調整と関連。','要件定義は理解できたが、事業性を重視した記述には難しさを感じた。']]

remove_drawings()
t1 = make_table(paragraph_with('表1　SIer・IT系・非IT系企業のシステム開発に関する調査'), q1, [0.9,1.95,1.95,1.95], 6.9, q1links)
t2 = make_table(paragraph_with('表2　情報系インターンシップの比較'), q4, [0.9,2.9,2.9], 7.0, q4links)
t3 = make_table(paragraph_with('表1　情報処理技術者試験（上級試験）午後Ⅰ過去問の調査'), q5, [1.7,1.7,1.7,1.7], 7.1)

q5src = doc.add_paragraph(style='スタイル2')
add_text(q5src, '出典：'); add_link(q5src, 'IPA「情報処理技術者試験 過去問題」', 'https://www.ipa.go.jp/shiken/mondai-kaiotu/index.html'); add_text(q5src, '（独立行政法人情報処理推進機構，2026年7月20日閲覧）．')
t3._tbl.addnext(q5src._p)

# Correct body references and add source hyperlinks as human-readable text.
for p in doc.paragraphs:
    if p.text.startswith('上流工程（コンサルティング'):
        p.text = p.text.replace('表1に比較', '表2に比較')
    if p.text.startswith('IPAの情報処理技術者試験'):
        p.text = p.text.replace('表1に調査結果', '表3に調査結果')
    if p.text.strip() == '表1　情報処理技術者試験（上級試験）午後Ⅰ過去問の調査':
        p.text = '表3　情報処理技術者試験（上級試験）午後Ⅰ過去問の調査'

source_replacements = {
 'NTTデータ株式会社，「プロフィール」': ('NTTデータ株式会社，「プロフィール」','https://www.nttdata.com/jp/ja/about-us/profile/'),
 'NTTデータグループ，「NTT DATAの事業領域」': ('NTTデータグループ，「NTT DATAの事業領域」','https://nttdata-recruit.com/business/field.html'),
 'サイボウズ株式会社，「事業案内」': ('サイボウズ株式会社，「事業案内」','https://cybozu.co.jp/company/business/'),
 'サイボウズ株式会社，「サイボウズの事業戦略」': ('サイボウズ株式会社，「サイボウズの事業戦略」','https://cybozu.co.jp/recruit/strategy/business/'),
 'サイボウズ株式会社，「kintone': ('サイボウズ株式会社，「kintone わたしたちの想い」','https://kintone.cybozu.co.jp/about_us/'),
 'トヨタ自動車株式会社，「IT・情報システム」': ('トヨタ自動車株式会社，「IT・情報システム」','https://www.toyota-recruit.com/career/project/course/information_system/'),
 'トヨタ自動車株式会社，「トヨタ自動車の情報子会社3社を統合」': ('トヨタ自動車株式会社，「トヨタ自動車の情報子会社3社を統合」','https://global.toyota/jp/newsroom/corporate/21271815.html'),
}
for p in doc.paragraphs:
    for prefix, (label, url) in source_replacements.items():
        if p.text.startswith(prefix):
            clear(p); add_link(p, label, url); add_text(p, '，2026年7月20日閲覧．'); break
    if p.text.startswith('Wikipedia，'):
        p._element.getparent().remove(p._element)
    elif p.text.startswith('記事の出典：NHKニュース'):
        clear(p); add_text(p, '記事の出典：'); add_link(p, 'ITmedia NEWS「ケンタッキー、くら寿司、やよい軒も……ニチレイ不正アクセス、外食・小売に影響拡大」', 'https://www.itmedia.co.jp/news/articles/2607/15/news127.html'); add_text(p, '（アイティメディア株式会社，2026年7月20日閲覧）／'); add_link(p, '株式会社ニチレイ「当社グループでのシステム障害発生について」', 'https://www.nichirei.co.jp/ir/news/2026/t_in226.html'); add_text(p, '（株式会社ニチレイ，2026年7月20日閲覧）．')
    elif p.text.startswith('記事の出典：日本経済新聞'):
        clear(p); add_text(p, '記事の出典：'); add_link(p, '日本経済新聞「三井住友銀行のシステム障害が復旧、関西で一時ATM使えず」', 'https://www.nikkei.com/article/DGXZQOUB290K30Z20C25A4000000/'); add_text(p, '（日本経済新聞社，2026年7月20日閲覧）／'); add_link(p, '日経クロステック「三井住友銀行で月末の振替に遅延」', 'https://xtech.nikkei.com/atcl/nxt/news/24/02554/'); add_text(p, '（日経BP，2026年7月20日閲覧）．')
    elif p.text.startswith('記事の出典：note'):
        clear(p); add_text(p, '記事の出典：'); add_link(p, 'note「伝言係になっていたPM、社長にキレられた話」', 'https://note.com/tange__jun/n/n6a2ddc086cfd'); add_text(p, '（丹下ジュン氏，2025年12月17日公開，2026年7月20日閲覧）．')
    elif p.text.startswith('記事の出典：Qiita'):
        clear(p); add_text(p, '記事の出典：'); add_link(p, 'Qiita「SESの現場SEだからこそ身につく7つのスキルとリアルな苦労」', 'https://qiita.com/Azuro/items/b13b0a0c86072476da44'); add_text(p, '（Azuro氏，2025年12月6日公開，2026年7月20日閲覧）．')

# Expand the report-body of Assignment 6 to the specified range and include sources.
q6end = paragraph_with('これらを総合すると，今後のシステム開発は，生成AIを前提とした開発速度の向上と，人間が担うべき設計判断・品質保証・セキュリティ確保・組織間調整という役割分担の再定義が，同時並行で進む方向にあると考えられる．')
add = 'また、AI活用を開発の生産性向上だけで評価するのでは不十分である。利用部門と開発部門が目的、データの扱い、品質基準を共有し、学習用データや生成物の権利・機密情報を管理するガバナンスが必要となる。特に生成AIが出力した設計書やコードは、もっともらしく見えても要件やセキュリティ要件を満たさない可能性があるため、レビュー、テスト、脆弱性診断を省略してはならない。AIを使いこなす組織ほど、標準化された開発プロセス、再利用できる知識基盤、継続的な人材育成を整え、人間の判断を支える形でAIを組み込むことが重要になる。こうした仕組みは、新しい技術を導入する際の不安を減らし、現場で継続的に改善を進める基盤にもなる。'
add = add.replace('、','，').replace('。','．')
q6end.add_run(add)

q6src = doc.add_paragraph(style='スタイル2')
add_text(q6src, '出典：'); add_link(q6src, 'IPA「DX白書」', 'https://www.ipa.go.jp/publish/wp-dx/index.html'); add_text(q6src, '（独立行政法人情報処理推進機構，2026年7月20日閲覧）／'); add_link(q6src, 'Qiita「エンジニア白書2026」', 'https://qiita.com/white_papers/2026'); add_text(q6src, '（Qiita株式会社，2026年7月20日閲覧）／'); add_link(q6src, 'IPA「情報セキュリティ白書」', 'https://www.ipa.go.jp/publish/wp-security/index.html'); add_text(q6src, '（独立行政法人情報処理推進機構，2026年7月20日閲覧）．')
q6end._p.addnext(q6src._p)

# Add a one-page Assignment 8 reflection.
q8 = paragraph_with('期末課題8：授業の感想')
q8body = doc.add_paragraph(style='スタイル2')
q8text = '本授業で特に印象に残ったのは、システム開発をプログラミングだけではなく、要件定義、設計、テスト、運用・保守、障害対応までをつなげて捉える視点である。これまで私はネットワークやインフラの技術に関心を持っていたが、安定したサービスを提供するためには、利用者の要求を理解し、関係者と調整しながら品質と安全性を守ることが不可欠だと理解した。システム障害の事例調査では、技術的な復旧だけでなく、影響範囲の把握、利用者への説明、代替手段の準備が重要であると学んだ。\n\nまた、AI駆動開発の課題を通じて、生成AIは実装や調査を効率化できる一方、目的の設定、要件の優先順位付け、生成物の確認は人間が担う必要があると実感した。今後はネットワーク、Docker、セキュリティの基礎を深めるとともに、チームでの開発やインターンシップを通じて、説明力と調整力も身に付けたい。授業への要望としては、実際の障害対応や要件定義を短時間で疑似体験できるグループ演習が増えると、各工程のつながりをさらに実感しやすいと考える。'
for i, part in enumerate(q8text.split('\n')):
    if i: q8body.add_run().add_break()
    add_text(q8body, part, 9)
q8._p.addnext(q8body._p)

# Replace placeholder repository URL with the repository actually present in this workspace when known.
for p in doc.paragraphs:
    if p.text.startswith('GitHubリポジトリのURL：'):
        clear(p); add_text(p, 'GitHubリポジトリのURL：'); add_text(p, '（公開後に実際のPublicリポジトリURLを記入）')
        break

# Use a single Japanese punctuation convention and a compact readable body format.
for p in doc.paragraphs:
    if p.text and 'http' not in p.text:
        for r in p.runs:
            r.text = r.text.replace('。', '．').replace('、', '，')
    if p.style.name == 'スタイル2':
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
        for r in p.runs:
            set_font(r, 8.5)

doc.save(OUT)
print(OUT)
