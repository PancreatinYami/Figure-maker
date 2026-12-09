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

### Codex에서 스킬 사용하기

클론한 `Figure-maker` 또는 같은 저장소의 하위 폴더를 Codex에서 열면 프로젝트에 포함된 `$research-figure`를 바로 호출할 수 있습니다.

다른 작업 폴더에서도 `$research-figure`를 호출하려면 `research-figure/` 폴더 전체를 사용자 전역 스킬 폴더에 복사하세요. 클론한 `Figure-maker` 폴더에서 한 번 실행합니다.

```sh
mkdir -p ~/.codex/skills
cp -R research-figure ~/.codex/skills/
```

복사 후 `~/.codex/skills/research-figure/SKILL.md`에 스킬 지침이 있고, 같은 폴더에 실행 스크립트와 참고 자료도 들어 있습니다. `CODEX_HOME`을 따로 설정한 경우에는 `$CODEX_HOME/skills/`에 복사하세요. `git pull`로 새 버전을 받으면 전역 복사본도 갱신하세요.

다른 폴더에서 그림을 만들 때도 의존성이 설치된 Python을 사용하세요. 위에서 만든 가상환경을 쓰려면 `Figure-maker/.venv/bin/python`의 절대 경로를 Codex에 알려주면 됩니다.

다른 프로젝트 한 곳에 등록하려면 `research-figure/` 폴더 전체를 그 프로젝트의 `.agents/skills/research-figure/`에 두세요.

## 내 데이터로 그리기

Codex에서 작업 폴더를 열고 `$research-figure`를 입력하세요. 스킬 이름만 입력하면 첫 요청 예시가 표시됩니다. Excel은 시트·셀 범위와 X·Y 열을, CSV는 사용할 열을 지정하세요. 그래프 종류와 축 제목·단위도 함께 적으면 됩니다.

> `$research-figure` `data.xlsx`의 `Summary!A1:G7`에서 막대+점을 그려줘. X는 `Dose`, 범례는 `Treatment`, 막대는 `Average ± SD`, 점은 `Rep1`–`Rep3`야. 축 제목은 `Dose (µM)`와 `Response (a.u.)`로 하고 크기는 120×80 mm로 해줘.

산점도, 선, 막대, 상자, 바이올린, 히트맵과 막대+점, 선+막대를 지원합니다. 기본 글꼴은 Arial Regular이고, 축 제목은 10 pt, 눈금과 범례는 9 pt입니다.

완성 SVG는 `figures/`에, 그림별 재생성 설정은 `figure-settings/`에 저장됩니다. 같은 프로젝트에서 추가로 그리면 두 폴더를 계속 사용합니다.

통계 검정을 요청하면 제공한 Excel의 사본에 `Statistics` 시트를 추가해 함께 제공합니다. 첫 사용 안내에서 지원 검정과 필요한 정보를 확인할 수 있습니다.

## 참고 이미지와 내 스타일 두기

그래프 작업 상위 폴더에 `figure-references/`와 `figure-styles/`를 나란히 만드세요.

```text
내-그래프-작업/
├── data.xlsx
├── figures/
├── figure-settings/
├── figure-references/
│   └── example.png
└── figure-styles/
    ├── personal/
    └── paper/
        └── paper-a.json
```

`figure-references/`에 참고 이미지나 SVG를 넣고 “`example.png`를 참고해서 논문 스타일 `paper-a`를 만들어줘”라고 요청하세요. 스킬이 색상·테두리·범례 위치 등을 `figure-styles/paper/paper-a.json`에 저장합니다. 개인 스타일은 `figure-styles/personal/`에 들어갑니다. 이후에는 “논문 스타일 `paper-a`로 그려줘”라고 지정하면 됩니다.

여러 프로젝트에 같은 스타일을 쓰려면 더 상위 폴더의 공용 `figure-styles/` 경로를 지정하세요.

[빠른 사용 매뉴얼](research-figure/references/quick-start.md) · [상세 명령 가이드](research-figure/references/commands.md)
