# 定理等の索引と訂正・追記

## 12種類の数学的記述の索引

各原稿の主LaTeXML HTML版から定理、定義、命題、補題、系、反例、事実、例、注意、構成、予想、問題を抽出する。
全体・種類別・年別とも名前・主張の全文・原稿名を検索し、主張の冒頭と検索語の周辺を表示する。
数式には元のMathMLを使う。証明と脚注は主張に含めない。入口は `/statements/`、種類別索引は `/statements/kinds/<種類>/`、
公開年別索引は `/statements/years/<年>/` に出力する。全件の機械可読データは
`/statements/statements.json` に残す。
旧URL互換コピーと別HTML版は重複を避けるため抽出対象にしない。
反例の解説は `content/counterexamples.json` に収録する。原稿の記述への案内は `guide`、
HTML版がなく元記事へ案内する場合は `original`、索引側で補った例は `supplement` とする。
補足例からは根拠となる本文の定義や主張へリンクし、原稿中の例と区別する。
明示登録のない原稿だけ「反例」タグから原稿単位の入口を補完する。
横断検索でさらに表示した件数と選択位置は同じ履歴項目に保存する。
各索引ページでは、検索語、種類、公開年、原稿を組み合わせて即時に絞り込める。選択条件は
URLにも保存されるため、絞り込み後のURLをそのまま共有できる。旧形式の
`/statements/?paper=<記事番号>` は対応する年別ページへ自動的に移動する。

同じ種類・原稿内ではHTML本文での出現順を保つ。各原稿ページからも、その原稿に
絞った索引へ進める。証明の読み比べは `content/proof-comparisons.json` に記録する。
各組の `entries` に原稿番号 `slug`、定理の識別子 `theorem`、準備となる項目の識別子
`preparation` と案内 `guide` を置く。生成時に定理名と識別子を検査し、索引と
公開用のHTMLにリンクを追加する。読み比べの案内は原稿の本文検索から除く。

トップページの「最近改訂した原稿」は各原稿の最新の公開変更を一件ずつ表示する。
`feed.xml` は初出の識別子を保ち、同じ原稿で同時刻の訂正・追記・改訂を一つの項目にまとめる。
原稿の系譜と改訂日は日本時間にそろえる。

LaTeXMLで種類を判定できない反例や、自動抽出結果を直したい項目は、該当する
`paper.json` の省略可能な `statements` に記録する。同じ `identifier` は自動抽出結果を
上書きする。

```json
"statements": [
  {
    "identifier": "Thmexample3",
    "kind": "counterexample",
    "title": "反例 3（条件を弱められない例）",
    "anchor": "#Thmexample3"
  }
]
```

`kind` は `theorem`、`definition`、`proposition`、`lemma`、`corollary`、`counterexample`、
`fact`、`example`、`remark`、`construction`、`conjecture`、`problem` のいずれかとする。
`anchor` は主HTML版内の `#` から始まる位置を指定する。

## 訂正・追記欄

全原稿ページに訂正・追記欄を表示する。記録のある原稿はファイルの入口に最終改訂日と変更点へのリンクを置く。日付は訂正・追記・公開改訂を日本時間で比較する。保護ファイルの変更だけが記録されている場合は、公開ファイル名を示し、内部承認理由は掲載しない。記録がない原稿にも「登録なし」と、記事番号と
URLが入力済みのGitHub Issue報告リンクを表示する。正式な記録は該当する `paper.json` の
`corrections` に追加する。

手でJSONを編集せず、リポジトリのルートで次のどちらかを実行できる。

```sh
python3 scripts/paper_tool.py add-correction 2015-08-28-01 \
  --summary "定理2の仮定に正規性を追加しました。" \
  --anchor "#Thmtheorem2"

python3 scripts/paper_tool.py add-addendum 2015-08-28-01 \
  --summary "関連する別証明への説明を追記しました。"
```

日時は実行時の日本時間で自動記録される。過去の記録を移すときだけ
`--recorded-at "2026-07-28T16:00:00+09:00"` を追加する。`--anchor` を指定した場合は、
主HTML版にその位置が本当に存在するかも検査する。同じ内容の二重登録は拒否する。

コマンドが表示する順番どおり、公開ページを生成して目視し、意図した変更なら公開基準を
更新して最終検査する。

```sh
python3 scripts/paper_tool.py stage _site
python3 -m http.server 8000 --directory _site
# ブラウザで確認後、サーバーは Control-C で終了する
python3 scripts/site_snapshot.py write _site
python3 scripts/paper_tool.py check-all
```

```json
"corrections": [
  {
    "recorded_at": "2026-07-28T16:00:00+09:00",
    "kind": "correction",
    "summary": "定理2の仮定に正規性を追加しました。",
    "anchor": "#Thmtheorem2"
  },
  {
    "recorded_at": "2026-07-29T10:00:00+09:00",
    "kind": "addendum",
    "summary": "関連する別証明への説明を追記しました。"
  }
]
```

`kind` は訂正なら `correction`、追記なら `addendum` とする。省略時は訂正として扱う。
`anchor` は省略でき、指定する場合は主HTML版内の `#` から始まる位置とする。
原稿ファイルを同時に直す場合は、従来どおり保護ファイルの変更承認とSHA更新も行う。
