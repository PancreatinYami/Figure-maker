# Research Figure 빠른 사용법

## 1. 그래프 요청하기

그래프 작업 폴더를 Codex에서 열고 `$research-figure`를 입력하세요. CSV나 Excel 파일, 그래프 종류, X와 Y에 쓸 열을 알려주세요. Excel은 시트와 셀 범위도 지정할 수 있습니다. 축 제목, 단위, 범례 열을 함께 주면 요청한 표기로 그립니다.

> `$research-figure` `data.xlsx`의 `Summary!A1:G7`로 막대+점을 그려줘. X는 `Dose`, 범례는 `Treatment`, 막대와 오차는 `Average ± SD`, 점은 `Rep1`–`Rep3`야. 축 제목은 `Dose (µM)`와 `Response (a.u.)`, 그림 크기는 120×80 mm로 해줘.

- **그래프 종류** 산점도, 선, 막대, 박스, 바이올린, 히트맵, 막대+점, 선+막대
- **크기** 85×65, 120×80, 180×100 mm 또는 가로·세로 직접 지정. 기본은 120×80 mm
- **글자** 기본 Arial Regular. 축과 색상 막대 제목은 10 pt, 눈금·범례·히트맵 숫자는 9 pt
- **선과 색상** 축과 데이터 선은 기본 1.25 pt. 기본 계열 색상은 [ggsci NPG NRC 10색](https://nanx.me/ggsci/reference/pal_npg.html)

## 2. 예제의 JSON 파일 읽기

| 파일 | 역할 |
|---|---|
| `recipes/*.json` | **그리기 전 입력 설정.** 예제 Excel의 시트·범위, 열 연결, 그래프 종류, 크기를 담고 있습니다. 일반 요청에서는 스킬이 요청에 맞춰 입력 설정을 만듭니다. |
| `figures/*.settings.json` | **그린 뒤 저장한 설정.** 실제로 적용한 스타일과 데이터 위치를 기록합니다. 같은 그래프를 다시 그리거나, 새 데이터로 바꿔 그릴 때 사용합니다. |
| `figures/*.svg` | **완성 그림.** Illustrator에서 열어 편집합니다. |

예를 들어 “이 `.settings.json`으로 새 Excel 데이터를 그려줘”라고 하면 저장된 설정을 재사용합니다. 새 기본값을 적용하려면 “최신 스타일로 다시 그려줘”라고 덧붙이세요.

## 3. 내 스타일 참고시키기

그래프 작업의 **상위 폴더**에 아래 두 폴더를 나란히 만드세요.

- **`figure-references/`**에는 따라 하고 싶은 예시 이미지나 SVG를 넣으세요.
- **`figure-styles/`**에는 스킬이 만든 스타일 JSON이 저장됩니다. 개인용은 `personal/`, 논문용은 `paper/`에 들어갑니다.

```text
내-그래프-작업/
├── data.xlsx
├── figure-references/
│   └── example.png
├── figure-styles/
│   ├── personal/
│   └── paper/
│       └── paper-a.json
└── figures/
```

> “`example.png`를 참고해서 논문 스타일 `paper-a`를 만들어줘.”

스킬은 `figure-references/example.png`에서 색상·테두리·범례 위치를 읽고, `figure-styles/paper/paper-a.json`에 저장합니다. 다음 그림부터는 “논문 스타일 `paper-a`로 그려줘”라고 요청하면 됩니다.

## 4. 다른 사람에게 공유하기

GitHub 저장소를 받거나 **`research-figure/` 폴더 전체**를 전달하세요. 폴더로 받은 사람은 자기 프로젝트의 `.agents/skills/research-figure/`에 두고, 해당 Python 환경에서 `requirements.txt`의 패키지를 설치하면 됩니다. 같은 개인·논문 스타일을 쓰려면 `figure-styles/`도 전달해 받는 사람의 그래프 작업 상위 폴더에 두세요.

Excel 형식별 입력, 통계, 스타일 설정의 세부 옵션은 [명령 가이드](commands.md)에 있습니다.
