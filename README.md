# 重ねんぴょう　情報掲示板

[掲示板](https://kokon-1031.github.io/kasanenpyo-info/) ・ [配信用JSON](https://kokon-1031.github.io/kasanenpyo-info/info.json) ・ [出典と集計条件](docs/sources.json)

世界、日本、文化、16か国の公開統計から日々の話題を探せる、非商用の掲示板です。各機関の資料は集計・抽出し、本文、個別の法人情報、個別の脆弱性情報は収録しません。各機関による公式配信ではありません。

## 集計
Python 3.12 と requirements.txt を使います。ローカルでは python -m unittest の後に python build.py を実行します。手動更新は GitHub Actions の「Build and publish the information board」から行えます。定期処理は毎日 05:23 UTC を予定しています。GitHub 側の混雑で実行が遅れたり、長期間リポジトリに活動がないとスケジュールが停止する場合があります。

- 各項目は対象期間と内容、値、出典の順に表示します。比較表の数値を含め、項目を押すと集計方法と元資料が開きます。地震の色帯は規模別の構成比で、0件の区分は省きます。
- 週は月曜開始。期間は各資料の tz に従います。取得日と公表日、集計対象期間を区別します。
- 初回公開に使う docs/info.json は実測の初期スナップショットです。日々の更新結果は Pages で公開します。リポジトリには日々のデータをコミットしません。
- 各実行で公開済みの JSON と初期値を照合し、取得エラーを起こした項目は前回値と取得時刻を保持します。全取得失敗時は更新を止めます。
- Cloudflare Radar のみ読み取り用の Actions シークレット CLOUDFLARE_RADAR_TOKEN が必要です。W02・C03 は Radar に接続できないときだけ、Georgia Tech IODA の国単位の到達性低下の検知数に切り替えます。C04 は欠測か前回値になります。トークンはファイルに書かないでください。
- 16都市の日照可能時間はページとワールドで計算します。地球と太陽の距離や月齢などはワールド専用です。

## JSON schema 1

generated は掲示板の生成時刻（UTC）。items の各キーは sources.json と対応します。v は主な値、unit は単位、period / from / to / tz は対象期間、release は公表日が特定できた場合の値、asof は最終取得成功日時。quality、note、detail に速報・対象範囲などを補います。空欄は 0 ではありません。

| state | 意味 |
|---|---|
| ok | 公表資料から抽出・集計 |
| partial | 一部の国が欠測、または最新週の目録が未確認 |
| stale | 取得失敗などで前回分を維持 |
| missing | 有効な値がまだない |

国別の bins は codes、countries、cities と同じ順で16要素、欠測は null。columnUnit が列の単位です。W01 のみ地震規模の5区分で labels と対応します。クライアントはアクセスのたびに情報元へ直接問い合わせる必要がありません。

## 出典と利用上の注意

[各項目の出典一覧](docs/sources.json)にある機関のデータを重ねんぴょう側で集計・加工しました。元データについて一括の再利用許諾はありません。

- W02・C03・C04 は [Cloudflare Radar](https://radar.cloudflare.com/) の観測結果から件数と割合を集計。[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) に従い非商用利用に限定します。
- W04 は [GitHub Advisory Database](https://github.com/advisories) の件数を集計。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- [UNdata](https://data.un.org/Host.aspx?Content=UNdataUse) の人口動態表から同一年の出生数と死亡数をそれぞれ抽出。登録年基準や推計値は除き、暫定数は注記しています。
- 気象庁、農林水産省、資源エネルギー庁、国税庁、警察庁・e-Stat、厚生労働省、消防庁の公表値を抜粋・再集計。個別の外国機関の資料や図表は掲載しません。季節の参照先は [気象庁の生物季節観測](https://www.data.jma.go.jp/sakura/data/)、[消防庁の搬送状況](https://www.fdma.go.jp/disaster/heatstroke/post3.html)、[厚生労働省の週報](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/kenkou/kekkaku-kansenshou01/houdou.html) です。
- [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) と [Wikimedia Analytics](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) を使用。発売・公開本数は登録範囲に限られます。月曜から日曜までの初回発売・公開予定を数え、詳細では取得日以前とそれより後を分けます。記事の閲覧順位は国別と言語版別を区別します。
- USGS、Crossref、openFDA、青空文庫についてもリンク先の条件を確認してください。速報・掲載数は過去に遡って訂正されることがあります。

- W02 は今週、C03 は今月に始まった障害をUTCで集計し、C04 は前日までの7日間の HTTP リクエストに占めるモバイル割合です。端末の所有率は示しません。
- NOAA SWPC、[NOAA GML マウナロア](https://gml.noaa.gov/ccgg/trends/data.html)、[NOAA NCEI Climate at a Glance](https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series)、USGS Volcano Hazards Program の数値を抜粋・集計。暫定値や観測対象が限られるものを含みます。防災判断には使用できません。
- NASA/JPL CNEOS の[地球接近記録](https://ssd-api.jpl.nasa.gov/doc/cad.html)は時刻系TDBで集計し、表示用に距離を換算しました。[GBIF.org](https://www.gbif.org/) は CC0 の人による観察記録の件数だけを集計します。
- [ECB・欧州中央銀行](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)の参考レートを抜粋。無償で参照できます。
- 総務省統計局の消費者物価指数・労働力調査・人口推計・家計調査、財務省貿易統計、日本政府観光局（JNTO）の訪日外客統計を抜粋・加工。気象庁発表の震源・震度情報を独自に集計しています。

## 拡張データと出典

既存の37項目と互換性を保ち、more に追加の集計値18項目と都市予報、祝日を収録。各記事を選択すると期間と出典が表示されます。

- [Open-Meteo](https://open-meteo.com/) の日別予報を[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)に基づき抽出、丸め、天気を日本語化。各都市の暦日と UTC 分単位の開始・終了を収録し、夏時間にも対応します。実測の過去記録 C01、C07 は別に残しています。
- [Wikimedia Analytics](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) の閲覧国別順位から国ごとに指定した言語版の通常記事を選択。全言語で先頭の通常記事と版も併記します。国別の公表対象外は空欄です。ページビューを話題性や人数には換算しません。
- [Georgia Tech IODA](https://ioda.inetintel.cc.gatech.edu/) の国単位の Active Probing の検知を国・開始時刻で集計する場合は provider が XI になります。Radar の障害と定義が異なるため合算しません。通信の判定や防災には使えません。
- [World Bank WDI](https://data.worldbank.org/) の世界人口、ITU インターネット利用率、再エネ発電割合、出生時平均余命を最新の公表統計年とともに表示（CC BY 4.0）。[気象庁](https://www.jma.go.jp/bosai/amedas/)アメダスを加工し、[内閣府](https://www8.cao.go.jp/chosei/shukujitsu/gaiyou.html)の祝日・休日一覧を抜粋。
- [NOAA SWPC](https://www.swpc.noaa.gov/) の太陽風、黒点数、電波強度、フレア、[NASA JPL](https://ssd-api.jpl.nasa.gov/doc/fireball.html) の火球エネルギーを抜粋・集計。月や日をまたぐ値は取得日と観測日を区別します。
