# DanceTrack

[提交页](https://www.codabench.org/competitions/14885/#/participate-tab) · Test Phase

- 首次登录、重新登录、切号及每次新增上传前，先读取指定的 `评估账号.txt`，按顺序跳过标记为 `DanceTrack 总额度已满` 的账号。文件不可读或账号无法匹配时暂停新增提交。已有编号仍回原账号取分。
- 任何阶段确认总额度已满，立即在对应账号旁写入上述标记并回读确认，保留其余内容。写回失败时暂停新增提交。每日额度用尽不标记为总额度已满。
- `Method name` 随机命名，`Speed in Hertz` 填 1–79 的随机整数，仅作表单占位。
- 在对应行详情打开 LOGS → Scoring output，从 `Scores` 读取 HOTA、DetA、AssA、MOTA、IDF1。
