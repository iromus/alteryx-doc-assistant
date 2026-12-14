# Alteryx 仕様書アシスタント

Alteryx ワークフロー(`.yxmd`)から、仕様書・流れの図(Mermaid)・気になる点を日本語で作る。概要は README.md。

- 手順:`.claude/skills/alteryx-doc/SKILL.md`(`/alteryx-doc <ファイル>`)
- 読み取り:`scripts/parse_yxmd.py`(Python 3 標準ライブラリのみ)
- サンプル:`samples/`(**すべて架空の合成データ。実在の組織・環境とは関係ない**)
- `*.expected.md` は評価用の正解。**判断するときに読んではいけない。**
