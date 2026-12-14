# Research Figure 명령 가이드

첫 요청 예시, 예제 파일의 구성, 참고 이미지 사용법, 스킬 공유 방법은 [빠른 사용 매뉴얼](quick-start.md)에 있습니다.

## 그래프를 요청할 때 필요한 정보

파일과 그래프 종류를 지정하세요. Excel의 경우 머리글 행을 포함한 **시트와 셀 범위**를 알려주세요. 범위에 머리글이 없다면 함께 알려주세요. 사용할 열은 실제 열 이름이나 Excel 열 문자로 지정할 수 있습니다.

그림에 표시할 X축·Y축 제목과 단위가 파일의 머리글과 다르거나 의미가 모호하면 원하는 표기를 알려주세요. Y축이 여러 개라면 각 계열이 어느 축을 사용할지 지정하세요. 사용할 데이터, 제목, 단위, 축 스케일이 모호하면 그림을 그리기 전에 확인합니다. 축 제목을 비워두고 싶으면 요청에 적어주세요.

| 그래프 | 필요한 정보 |
|---|---|
| 산점도, 선 그래프 | X와 Y에 쓸 열. 계열이 여러 개라면 각 계열의 Y 열과 표시 이름 |
| 막대 그래프 | X 그룹과 평균·표준편차(SD) 열. 원자료를 줄 경우에는 평균과 표본 SD 계산 요청. 막대마다 측정값이 하나라면 그 점을 명시 |
| 막대+점 | 막대 그래프에 필요한 정보와 반복 측정 열 또는 원자료 범위. 각 막대와 반복값은 같은 X 그룹으로 연결 |
| 선+막대 | 공통 X 열, 선의 Y 열, 막대의 평균과 SD. 단위가 다르면 각 계열에 사용할 축을 지정 |
| 상자, 바이올린 | X 그룹과 Y 개별 측정값. 한 행에 측정값 하나 |
| 히트맵 | 행 이름, 열 이름, 값. 행렬이나 한 행에 값 하나가 들어 있는 긴 형식 표로 제공 |

축 범위와 눈금 간격, 범주 순서, 스타일 이름, 그림 크기, 이전 그림에서 가져올 설정도 지정할 수 있습니다.

> `Sheet1!R15:T21`로 그룹 막대를 그려줘. R열을 X로, `Trp`와 `Product`를 각 막대로 써줘. 각 막대의 측정값은 하나야. 축 제목은 생략하고 이전 그림과 가로폭을 맞춰줘.

> `Measurements!A1:G4`에서 `Group`별로 `Average`와 `STDEV`를 그리고 `Rep1`–`Rep4`를 막대 옆에 표시해줘. X축 제목은 `Treatment`, Y축 제목은 `Response (a.u.)`로 해줘. `Measurements!A7:B19`의 원자료로 지정한 세 그룹의 일원 ANOVA도 해줘.

### 막대의 0 기준선과 두 버전 맞추기

막대가 놓인 선형 값 축에서는 평균, 오차 막대 양 끝, 반복 측정점, 같은 축에 있는 다른 계열까지 범위에 포함합니다. 자동 범위에서는 이 값들이 모두 0 이상이면 아래쪽 끝을 0에 맞추고, 모두 0 이하이면 위쪽 끝을 0에 맞춥니다. 모두 0이면 아래쪽 끝을 0에 맞춥니다. 양수와 음수가 함께 있으면 0은 범위 안에 들어갑니다. 산점도나 박스 플롯처럼 막대가 없는 축의 범위는 데이터에 따라 정합니다. 사용자가 지정한 `limits`와 `scale`을 우선합니다. 막대의 값 축에는 0을 표시할 수 있는 선형 스케일을 사용합니다.

반복점의 값이 정확히 0이고 0이 축의 끝에 있으면 점의 중심을 기준선에 두고 전체 점을 표시합니다. 같은 데이터로 막대+점과 막대만 있는 버전이 필요하면 “축 범위와 막대 배치를 맞춰 두 버전으로 그려줘”라고 요청하세요. JSON에서는 그림 크기와 스타일, `replicates` 또는 `replicate_data` 연결이나 `mean_sd` 설정을 두 버전에 동일하게 두고, 막대만 그릴 버전의 막대 레이어에 `"show_points":false`를 지정합니다. 그러면 점이 없는 버전에도 같은 축 범위와 막대 위치·폭이 적용됩니다.

## JSON 설정과 그림 생성

입력 데이터의 경로는 JSON 설정 파일이 있는 폴더를 기준으로 작성하세요. Excel의 R열처럼 열 위치를 직접 지정할 때는 `@R`을 사용합니다. 열 문자로 지정하면 해당 열의 머리글이 비어 있어도 됩니다.

아래 명령은 스킬을 `.agents/skills/research-figure/`에 설치한 그래프 작업 상위 폴더에서 실행하는 예입니다. `figures/figure.svg`로 출력하면 그림별 설정은 `figure-settings/figure.settings.json`에 저장됩니다. `figures/paper-a/figure.svg`처럼 하위 폴더를 쓰면 설정 폴더에도 `paper-a/`가 생깁니다. `figures/` 밖을 출력 경로로 지정하면 설정은 SVG 옆에 저장됩니다. 렌더러는 저장된 설정의 데이터와 스타일 라이브러리 경로를 해당 JSON의 위치에 맞춰 기록합니다.

```json
{
  "sources": {
    "plot": {"file": "measurements.xlsx", "sheet": "Sheet1", "range": "R15:T21"}
  },
  "figure": {
    "size": "standard",
    "x": {"column": "@R", "scale": "category", "rotation": 30},
    "layers": [
      {"kind": "bar", "y": "Trp", "label": "Trp", "single_observation": true},
      {"kind": "bar", "y": "Product", "label": "Product", "single_observation": true}
    ]
  }
}
```

```sh
python3 .agents/skills/research-figure/scripts/render_figure.py plot input.json --output figures/figure.svg
python3 .agents/skills/research-figure/scripts/render_figure.py plot figure-settings/figure.settings.json --data new.xlsx --output figures/next.svg
python3 .agents/skills/research-figure/scripts/render_figure.py plot input.json --match-width figure-settings/figure.settings.json --output figures/aligned.svg
```

`--data new.xlsx`를 사용하면 기본 데이터 원본과 같은 Excel 파일을 참조하던 모든 범위에 새 파일을 적용합니다. 이름이 `raw`인 원본만 바꾸려면 `--data raw=other.xlsx`를 사용하세요.

CSV는 `{"file":"data.csv"}`로 지정합니다. 머리글이 없는 표는 `"header":false`로 설정하고, Excel 열은 `@<letter>`, CSV 열은 `"1"`, `"2"`처럼 위치로 지정하세요. Excel 수식 셀은 파일에 저장된 계산값을 읽습니다. 계산값이 비어 있다면 Excel에서 수식을 계산해 저장하거나 해당 셀에 값으로 붙여넣으세요.

### Excel 표 구조별 설정

| 표 구조 | JSON 설정 방법 |
|---|---|
| 범주별로 한 행씩 있고 계열이 여러 열로 나뉜 표 | 범위 하나를 지정하고 각 계열을 해당 평균·SD·반복 측정 열에 연결합니다. |
| 원자료 한 건마다 한 행이 있고 계열을 구분하는 열이 있는 표 | 같은 범위를 참조하는 데이터 원본을 계열별로 만들고 `where`에 일치하는 계열 이름을 입력합니다. |
| 요약값과 원자료가 서로 다른 시트나 구역에 있는 표 | 범위별로 원본을 지정합니다. `replicate_data`를 사용해 동일한 X 그룹의 원자료 점을 요약 막대에 연결합니다. |
| 머리글이 병합되거나 여러 행에 걸쳐 있고 이름이 반복되는 표 | 마지막 머리글 행부터 범위를 지정합니다. 중복 머리글은 `@E`처럼 열 문자로 구분합니다. |
| 범주가 열에 있고 측정값이 행에 있는 표 | 선택한 범위에 `"transpose":true`를 설정하고 행과 열을 바꾼 뒤의 머리글 이름으로 열을 지정합니다. |

한 행에 측정값 하나가 있는 원자료는 원본에서 `"where":{"Treatment":"Control"}`처럼 계열을 선택할 수 있습니다. `{"kind":"bar","source":"control","y":"Response","aggregation":"mean_sd"}`처럼 설정하면 표본 SD와 원자료 점을 표시합니다. 이 방식은 막대마다 측정값이 두 개 이상 필요합니다. 막대와 오차 막대만 그리려면 `"show_points":false`로 설정하세요. 평균·SD를 제공하고 원자료가 별도 표에 있다면 막대 레이어에 `"replicate_data":{"source":"control-raw","x":"Dose","y":"Response"}`를 지정하세요. 해당 계열의 원자료와 요약값 범위에는 같은 X 그룹이 들어 있어야 합니다.

- **레이어**는 `kind`, `y`로 지정하고 필요에 따라 `label`, `source`, `x`, `axis`, `color`, `marker`, `linestyle`을 추가합니다. 막대는 SD 열을 `error`에, 같은 행의 반복 측정 열을 `replicates`에 지정합니다. X축 눈금은 막대 또는 그룹 막대의 중심에 맞춥니다. 반복점의 기본 지름은 4 pt이고 막대 오른쪽 가장자리에서 1 pt 떨어진 곳에 표시합니다. 필요한 경우 점을 오른쪽으로 벌립니다. 스타일에서 `bar_replicate_diameter_pt`와 `bar_replicate_gap_pt`로 조정할 수 있습니다. 상자 그림은 `whisker_iqr`를 지원하고, 바이올린과 선 그래프는 `show_points`로 점을 표시할 수 있습니다.
- **막대 간격**은 기본 그룹 폭이 90%이며, 그룹 내 각 계열에 배정한 폭의 4%를 기본 간격으로 둡니다. 스타일에서 `bar_group_width`와 `bar_slot_gap`으로 조정합니다. 반복점이 있는 막대는 `bar_replicate_slot`으로 점 공간을 조절합니다. 한 그룹에 막대가 많으면 그룹 폭을 먼저 넓혀보고, 막대 사이에 점과 점의 테두리가 들어가는지 확인하세요.
- **막대 편집**은 Illustrator에서 개별 SVG 경로를 선택해 모양, 채우기, 테두리를 바꾸면 됩니다. 축 범위 밖의 부분은 경계에서 자릅니다.
- **축**은 `figure.x`와 순서가 있는 `figure.y_axes` 목록으로 지정합니다. 확인한 축 제목과 단위는 `label`에 적고, 각 Y축에 `id`를 부여합니다. 첫 Y축은 왼쪽에 놓이며, 오른쪽에는 목록 순서대로 최대 세 개를 안쪽부터 배치합니다. 필요에 따라 `scale`, `limits`, `ticks`, `step`, `cross_at`을 지정하세요. 범주형 X의 순서는 `order`로 정할 수 있으며, 기본은 입력 순서입니다. 숫자와 날짜는 값의 차이에 비례하는 간격으로 표시합니다.
- **히트맵**은 레이어 하나를 사용합니다. 행렬은 `rows`와 `columns`, 긴 형식 표는 `x`, `y`, `value`를 지정합니다. `cmap`, `center`, `color_limits`, `annotations`, `color_label`도 설정할 수 있습니다.
- **그림 크기**는 `compact`(85 × 65 mm), `standard`(120 × 80 mm), `wide`(180 × 100 mm) 중에서 선택하거나 `[width_mm,height_mm]`로 지정합니다. 이전 그림과 가로폭만 맞출 때는 `--match-width`, 높이만 맞출 때는 `--match-height`를 사용하세요. 크기를 맞출 때도 제목, 눈금, 기호에는 지정된 pt 크기를 적용합니다.
- **스타일**은 `preset`, 개인 스타일 이름 `personal`, 논문 스타일 이름 `paper`, 그림별 조정값 `overrides`로 설정합니다. 기본 제공 프리셋은 `grouped-open`, `bar-reference`, `dual-y-replicates`, `fold-change-box`, `comparison-scatter`, `log-value-scatter`, `diverging-heatmap`입니다. 재현할 수 있도록 실제 적용된 스타일을 JSON 설정에 저장합니다.
- **범례 색상**은 범례 이름이 처음 나오는 순서에 따라 지정합니다. 같은 `label`의 레이어는 한 색을 공유합니다. 기본 NPG 10색 다음에는 보라색 `#88359A`를 배정하고, 이후에는 팔레트 순서대로 다시 사용합니다. 여러 그림의 범례 순서나 계열 구성이 달라도 같은 색을 쓰려면 스타일의 `series_colors`에 범례 이름과 색을 지정해 공유하세요. 레이어의 명시적 `color`는 같은 이름의 계열 전체에 적용됩니다.
- **글꼴과 글자 크기**는 글꼴을 `font`, 굵기를 `font_weight`로 지정합니다. 제목은 `axis_font_pt`, 눈금과 히트맵 셀 숫자는 `tick_font_pt`, 범례는 `legend_font_pt`로 설정합니다. 과학적 표기법의 배율처럼 기타 표기에 쓰는 글자 크기는 `font_size_pt`로 지정합니다.
- **산점도 점 크기**는 기본 산점도 프리셋에서 4.25 pt입니다. `point_diameter_pt`로 조정할 수 있습니다.

## 통계 검정과 결과 Excel

검정 종류, **원자료가 들어 있는 정확한 셀 범위**, 사용할 열, 비교할 그룹이나 짝을 알려주세요. 그래프와 통계가 서로 다른 범위를 읽으면 각각 이름이 있는 원본을 지정합니다. 독립 비교에서는 각 관측값이 검정의 실험 단위 하나에 해당해야 합니다. 대응 비교는 짝을 식별하는 ID 열을 지정하세요. 검정 설계가 모호하면 사용자에게 확인합니다.

두 독립표본 t-검정은 모두 각 그룹의 모집단이 정규분포를 따른다고 가정합니다. **Student t-검정**은 두 모집단의 분산이 같다고 가정할 근거가 있을 때 사용합니다. **Welch t-검정**은 등분산 가정 없이 두 평균을 비교하므로 분산이 다르거나 같다고 보기 어려운 경우에 사용할 수 있습니다. [독립표본 t-검정의 가정](https://libguides.library.kent.edu/spss/independentttest) · [SciPy t-검정](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html)

JSON 설정의 `analysis` 배열에 검정을 추가합니다. 각 항목에는 결과 이름 `name`과 데이터 원본 이름 `source`를 지정할 수 있습니다. 관련 검정들을 함께 Holm 보정하려면 같은 `family`를 지정하세요.

| 검정 | 설정 항목 |
|---|---|
| `welch_t` | 그룹 열 `group`, 측정값 열 `value`, 서로 독립인 두 그룹의 이름 `groups` |
| `student_t` | 같은 항목을 지정하며 등분산을 가정하는 독립표본 t-검정에 사용 |
| `paired_t` | 같은 항목과 짝을 맞출 ID 열 `pair` 지정 |
| `anova` | 그룹 열 `group`, 측정값 열 `value`, 서로 독립인 세 그룹 이상의 이름 `groups`. 사후검정은 `post_hoc`으로 지정 |
| `pearson`, `spearman` | 한 행에 대응하는 두 값이 있도록 `x`와 `y`를 지정 |

t-검정과 상관분석은 기본적으로 양측 검정을 사용합니다. 방향성이 있는 검정은 `alternative`로 지정하세요. 결측값이 있는 관측치를 의도적으로 제외하려면 `missing:"omit"`을 사용합니다. 여러 계획 비교를 함께 보정하려면 같은 `family`를 지정하세요. 결과에는 원래 p값과 Holm 보정 p값을 모두 기록합니다. 관측값이 너무 적거나 상관분석의 열 값이 모두 같거나 통계량이 정의되지 않으면, 사유를 적고 검정 통계량과 p값 칸을 비워둡니다. Spearman은 관측값 쌍이 8개까지면 정확 순열 검정을, 9개부터 500개까지면 난수 시드를 고정한 9,999회 순열 검정을 사용합니다. 500쌍을 넘으면 점근 p값을 계산합니다.

```json
{
  "method": "welch_t",
  "name": "Control vs treatment",
  "source": "raw",
  "group": "Group",
  "value": "Value",
  "groups": ["Control", "Treatment"],
  "family": "planned treatment comparisons"
}
```

검정을 요청하면 제공한 Excel을 사본으로 저장하고 `Statistics` 시트를 추가합니다. 이 시트에는 검정 결과, 그룹별 표본 수·평균·표본 SD, 사용한 원자료 범위가 기록됩니다. `Statistics` 시트가 이미 있으면 `Statistics (2)`처럼 다음 이름으로 추가합니다. 원본 Excel은 그대로 사용할 수 있습니다. CSV만 사용한 경우에는 검정 결과용 Excel을 새로 만듭니다.

결과 파일은 SVG 옆에 `figure.stats.xlsx`로 저장됩니다. 원본이 `.xlsm`이면 같은 형식으로 저장합니다. 경로를 지정하려면 `--stats-output`을 사용하세요. Excel 파일이 여러 개라면 결과 시트를 넣을 통합 문서를 알려주세요. JSON의 `stats_workbook` 또는 `--stats-workbook SOURCE`에는 그 파일을 참조하는 `sources` 항목의 이름을 넣습니다. 논문에 결과를 보고하기 전에 표본 수와 검정 상태를 확인하세요.

### 일원 ANOVA 사후검정 선택

고전적 일원 ANOVA와 아래 사후검정은 관측값의 독립성, 그룹 내 정규성, 그룹 간 등분산을 가정합니다. 비교하려는 범위에 맞춰 ANOVA 항목에 `post_hoc`을 추가하세요. [SciPy 일원 ANOVA](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.f_oneway.html)

- **모든 그룹 쌍을 비교**하려면 Tukey HSD를 선택합니다. 그룹별 표본 수가 다르면 Tukey–Kramer 방식이 적용됩니다. 설정은 `"post_hoc":{"method":"tukey_hsd"}`입니다. [SciPy Tukey 검정](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.tukey_hsd.html)
- **대조군과 각 실험군을 비교**하려면 Dunnett 검정을 선택하고 대조군을 지정합니다. 설정은 `"post_hoc":{"method":"dunnett","control":"Control"}`입니다. `Control`을 `groups`에 적은 실제 대조군 이름으로 바꾸세요. [SciPy Dunnett 검정](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.dunnett.html)

결과 Excel에는 전체 ANOVA와 사후검정 결과를 각각 기록합니다. 사후검정의 `comparison`은 비교한 그룹, `mean_difference`는 앞 그룹에서 뒤 그룹을 뺀 평균 차이, `p_adjusted`는 해당 방법으로 다중 비교를 보정한 p값입니다.

## 반복 사용할 스타일 저장과 선택

스타일 지정이 없는 새 그림은 스킬의 내장 기본값으로 그립니다. 기본 막대 프레임은 사방이 닫힌 박스형입니다. 이전 그림, SVG, 설정 파일이나 프리셋의 스타일을 쓰려면 참고 대상을 지정하거나 저장된 설정으로 재생성을 요청하세요. 상위 폴더의 Excel 파일명이나 시트·셀 범위가 같아도 스타일은 명시적으로 지정한 자료에서만 가져옵니다. 어떤 참조를 뜻하는지 모호하면 적용 전에 확인합니다. 가로폭이나 높이만 맞춰달라는 요청은 지정한 치수에만 적용합니다.

개인·논문 스타일을 이름으로 선택하면 그래프 작업 상위 폴더에서 `figures/`, `figure-settings/`와 나란히 놓인 `figure-styles/`를 사용합니다. 개인 스타일은 `<library>/personal/<name>.json`, 논문 스타일은 `<library>/paper/<name>.json`에 저장합니다. 명령줄에서 라이브러리를 지정하지 않으면 스킬 폴더의 `styles/`에서 선택한 이름을 찾습니다. 작업 폴더의 라이브러리나 여러 프로젝트가 공유하는 상위 폴더의 라이브러리는 `style.library`로 지정하세요. 아래는 JSON 파일도 작업 상위 폴더에 있을 때의 예입니다.

```json
{
  "style": {
    "library": "./figure-styles",
    "personal": "lab",
    "paper": "paper-2026"
  }
}
```

라이브러리를 절대 경로로 지정하면 JSON 파일 위치에 관계없이 사용할 수 있습니다. 상대 경로는 JSON 파일이 있는 폴더를 기준으로 해석해, 그림 설정을 저장할 때 해당 라이브러리를 참조할 수 있도록 기록합니다. 명령줄에서 `--style-library DIRECTORY`를 사용할 때는 현재 작업 디렉터리 기준의 상대 경로나 절대 경로를 지정하세요. 스타일은 기본 제공, 개인, 논문, 그림별 조정값 순으로 적용합니다. 저장된 그림을 다시 그릴 때 현재 라이브러리의 스타일을 불러오려면 `--refresh-style`을 사용하세요. `--style-library`를 지정해도 적용할 스타일을 다시 읽습니다.

## 참고 이미지에서 스타일 만들기

그래프 작업 상위 폴더의 `figure-references/`에 예시 이미지나 SVG를 넣어두세요. 사용할 이미지의 파일 이름, 프리셋 이름, 개인용인지 논문용인지 지정합니다. 예를 들어 “`example.png`를 참고해서 논문 스타일 `paper-2026`으로 만들어줘”라고 요청하면 `figure-styles/paper/paper-2026.json`에 저장합니다. 다른 위치의 이미지는 파일 경로를 지정하거나 채팅에 첨부할 수 있습니다.

스킬은 이미지에서 확인할 수 있는 색상, 축 테두리, 범례 위치, 격자 표시 여부 등을 저장합니다. 물리적 치수는 확인된 측정값이나 사용자가 지정한 값을 사용하고, 확인이 어려운 값에는 그림의 기본 설정을 적용합니다. 저장한 프리셋은 다른 데이터에도 적용할 수 있습니다. 어떤 데이터를 사용할지와 축 제목·단위 표기는 각 그림을 요청할 때 정합니다.

생성되는 파일에는 다음과 같은 스타일 조정값이 들어갈 수 있습니다.

```json
{
  "frame": "open",
  "grid": false,
  "palette": ["#1e477a", "#5d4677"],
  "legend_location": "below"
}
```

```sh
python3 .agents/skills/research-figure/scripts/render_figure.py save-style overrides.json --scope paper --name paper-2026 --style-library ./figure-styles
```

## Illustrator 수정 사항을 스타일로 저장하기

수정한 아트보드를 편집 가능한 텍스트가 포함된 SVG로 내보내세요. **객체 ID → 레이어 이름(Object IDs → Layer Names)**을 선택하고 원본 아트보드의 크기를 사용합니다. 원본과 수정본을 비교하면 재사용 가능한 스타일 변경을 확인할 수 있습니다.

```sh
python3 .agents/skills/research-figure/scripts/render_figure.py learn original.svg edited.svg
python3 .agents/skills/research-figure/scripts/render_figure.py learn original.svg edited.svg --apply --scope paper --name paper-2026 --style-library ./figure-styles
```

작업 상위 폴더에 있는 JSON 파일에서는 `"style":{"library":"./figure-styles","paper":"paper-2026"}`로 저장한 논문 프리셋을 적용합니다. 개인용 프리셋은 `personal`로 지정하세요. 비교 과정에서는 일치하는 객체의 색상, 선 두께, 글꼴 설정 등을 읽습니다. 일부 객체만 바뀌었다면 적용 범위를 확인한 뒤 프리셋이나 해당 그림의 JSON 설정에 반영하세요. 점 모양, 범례 위치, 축 테두리 표시처럼 참고 이미지에서 직접 지정해야 하는 항목도 같은 스타일 파일에 담을 수 있습니다.
