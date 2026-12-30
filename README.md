# snow-depth-3d

札幌周辺の積雪深を固定カメラの写真から推定し、実測値と比べてMapLibre GL JSで立体表示する実験です。最初の対象は北海道当別町の白樺公園と西当別コミュニティーセンターです。

**白樺公園で、撮影時刻と積雪計が一致した正式な照合は0件です。** 校正に使わなかった日の平均絶対誤差（MAE）5 cm以内を暫定目標にしています。判定できた割合もあわせて評価します。

[検証課題と完了条件](docs/issues/README.md) · [GitHub Issues](https://github.com/shiwaku/snow-depth-3d/issues) · [カメラ候補一覧](docs/cameras.md)

## これまでに分かったこと

| 検証 | 結果 | 解釈 |
| --- | --- | --- |
| [白樺公園の予備試験](docs/shirakaba.md) | 画像からの概算35 cm、視聴時の実測44 cm | 撮影時刻が不明で、事前に過去の値も見ていたため正式な採点から除外 |
| [公開写真の黒い帯を測定](docs/stripe.md) | 提供者のラベルに対するMAE 3.09 cm。遠近補正後0.98 cm | 同日の約8分間に撮影した10枚。補正は同じ写真で試した参考値。ほかに判定保留1枚 |
| [画像を使わない予測との比較](docs/shirakaba.md#実測から分かったこと) | 2026年1月の評価期間で近隣地点の実測を使った場合のMAE 18.38 cm | 地点差があるため、推定地点の実測と比較する |

## 手元で試す

[柱の測定画面](ruler/index.html) はダウンロードした `ruler/index.html` をブラウザで開くと使えます。画像の処理は端末内で完結します。同じ画角の無雪時と積雪時の写真で、柱の目印と根元を指定します。

**積雪深の目安 ＝ 柱の実寸 ×（1 − 積雪時に見える長さ ÷ 無雪時の長さ）**

実寸が不明な場合は隠れた割合を表示します。柱に屋根がかかっていたり、道路から雪を寄せた場所に立っていたりすると、近くの積雪計と異なることがあります。[測り方と誤差の考え方](docs/ruler.md)

### 通信なしのデモ

Python 3.10以上の標準ライブラリで実行できます。以下は架空の値を `demo/` に生成し、積雪深の照合、欠測処理、地図用データの出力を試す例です。再実行時は `python demo.py -o 別の出力先` を使ってください。

```sh
python demo.py
python score.py demo/observations.json demo/predictions.csv -o demo/score.json
python benchmark.py demo/observations.json --predictions demo/predictions.csv --start 2000-01-01T09:00 -o demo/benchmark.json
```

3件のうち同じ時刻に照合できるのは1件です。推定41 cm、比較値44 cmで絶対誤差3 cm。残りは推定不能と観測欠測の各1件で、0 cmとは区別します。

### 当別町の観測値を使う

原画像、町の帳票や観測データ一式、回答との対応表は収録していません。下記の `fetch` は[当別町の気象時報](https://tobetsu.tenki.ne.jp/)に1地点あたり1回接続します。日付は対象日に合わせてください。町の画面で使われる取得先のため、仕様が変わる可能性があります。継続収集や再配布を行う場合は提供元の利用条件を確認してください。

```sh
python snow.py fetch 2026-12-30 -o private/weather
python snow.py convert private/weather/raw -o private/replay
```

- 001は白樺公園、002は西当別です。1地点の場合は `--station 001` を追加します。
- 時刻は日本時間です。10分値は00:10から24:00までで、翌日の00:00は前日の帳票に含まれます。積雪深と過去1時間の降雪量は別の値です。
- [町の月別日報](https://www.town.tobetsu.hokkaido.jp/soshiki/kensetsu/52795.html)のZIPを入手済みなら、`python snow.py archive 29500.zip 29502.zip -o private/january` で毎正時のデータに変換できます。
- [評価手順](docs/shirakaba.md)に従い、撮影日時と地点を記録して、実測を伏せたまま推定します。`predictions.example.csv` を複製して使い、推定不能なら値だけ空欄にします。採点時は撮影時刻を丸めません。
- `camera.py` は町の公式ページで埋め込み先を確認します。映像の録画や定期実行の機能はありません。

## MapLibre GL JS

`maplibre-snow.mjs` とデモで出力した `demo/columns.geojson` をアプリから参照できる位置に置き、作成済みの地図に追加します。デモを表示するときは画面上に「架空データ」と示してください。

```js
import { addSnowColumns } from './maplibre-snow.mjs'

map.on('load', () => {
  map.jumpTo({ center: [141.4785, 43.208], zoom: 11.7, pitch: 50 })
  const snow = addSnowColumns(map, './demo/columns.geojson', 500)
  // データ更新時に snow.update(次のGeoJSON) を呼びます。
})
```

円柱は半径60 mの地点記号です。[押し出し高さの単位](https://maplibre.org/maplibre-style-spec/layers/#fill-extrusion-height)はメートル。倍率500倍なら44 cmを220 mの高さで表示します。実際の積雪深は `snow_depth_cm` に保持します。実測、推定、架空の値は区別して、時刻、倍率、単位、出典を示してください。地図上での表示確認は[検証課題](docs/issues/06-maplibre.md)に残しています。

[白樺公園](https://mapcarta.com/ja/W565178407)・[西当別](https://mapcarta.com/ja/W566491810)の座標は施設の代表点です。センサーやカメラの正確な位置は未確認です。施設位置 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)（ODbL）, via Mapcarta。観測値の出典は[当別町気象観測システム](https://tobetsu.tenki.ne.jp/)です。

## テスト

PythonとNode.js 20以上で実行できます。Python標準ライブラリ以外の依存関係は[黒い帯の追加実験](docs/stripe.md)だけです。

```sh
python -m unittest -q
node --test tests/snow-ruler.test.mjs tests/maplibre-snow.test.mjs
```
