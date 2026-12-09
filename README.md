# Figure-maker

CSV·Excel 데이터로 논문용 그래프를 만들고, Illustrator에서 편집할 수 있는 SVG와 재사용 설정을 저장합니다. Codex에서는 `$research-figure`로 호출합니다.

## GitHub에서 받아서 설치하기

저장소 접근 권한이 있는 GitHub 계정으로 인증하세요. Git과 Python 3.9 이상이 필요합니다. 아래는 macOS와 Linux 터미널에서 실행하는 예입니다.

```sh
git clone https://github.com/PancreatinYami/Figure-maker.git
cd Figure-maker
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r research-figure/requirements.txt
```

이미 받아둔 저장소를 업데이트할 때는 `Figure-maker` 폴더에서 `git pull`을 실행하세요.

## 내 데이터로 그리기

Codex에서 작업 폴더를 열고 `$research-figure`를 입력하세요. 스킬 이름만 입력하면 첫 요청 예시가 표시됩니다. Excel은 시트·셀 범위와 X·Y 열을, CSV는 사용할 열을 지정하세요. 그래프 종류와 축 제목·단위도 함께 적으면 됩니다.

> `$research-figure` `data.xlsx`의 `Summary!A1:G7`에서 막대+점을 그려줘. X는 `Dose`, 범례는 `Treatment`, 막대는 `Average ± SD`, 점은 `Rep1`–`Rep3`야. 축 제목은 `Dose (µM)`와 `Response (a.u.)`로 하고 크기는 120×80 mm로 해줘.

산점도, 선, 막대, 상자, 바이올린, 히트맵과 막대+점, 선+막대를 지원합니다. 기본 글꼴은 Arial Regular이고, 축 제목은 10 pt, 눈금과 범례는 9 pt입니다.

## 터미널에서 예제로 확인하기

설치한 Python 환경에서 아래 명령을 실행하면 합성 Excel 데이터와 입력 설정을 만든 뒤, 예제 막대+점 그래프 하나를 그립니다.

```sh
python research-figure/tests/excel_layouts.py figure-output/demo
python .agents/skills/research-figure/scripts/render_figure.py plot \
  figure-output/demo/recipes/01_wide_summary_and_replicates.json \
  --output figure-output/demo/figures/example.svg
```

결과는 `figure-output/demo/figures/example.svg`와 `example.settings.json`입니다. `recipes/`의 JSON은 그리기 전에 쓰는 입력 설정이고, `.settings.json`은 실제 적용된 설정을 기록해 새 데이터로 다시 그릴 때 쓰는 파일입니다.

## 참고 이미지와 내 스타일 두기

그래프 작업 상위 폴더에 `figure-references/`와 `figure-styles/`를 나란히 만드세요.

```text
내-그래프-작업/
├── data.xlsx
├── figure-references/
│   └── example.png
└── figure-styles/
    ├── personal/
    └── paper/
        └── paper-a.json
```

`figure-references/`에 참고 이미지나 SVG를 넣고 “`example.png`를 참고해서 논문 스타일 `paper-a`를 만들어줘”라고 요청하세요. 스킬이 색상·테두리·범례 위치 등을 `figure-styles/paper/paper-a.json`에 저장합니다. 개인 스타일은 `figure-styles/personal/`에 들어갑니다. 이후에는 “논문 스타일 `paper-a`로 그려줘”라고 지정하면 됩니다.

다른 프로젝트에서 사용하려면 `research-figure/` 폴더 전체를 그 프로젝트의 `.agents/skills/research-figure/`에 두세요.

[빠른 사용 매뉴얼](research-figure/references/quick-start.md) · [JSON, 명령줄, 통계 옵션](research-figure/references/commands.md)
