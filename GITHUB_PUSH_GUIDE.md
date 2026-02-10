# GitHub 提交指南

## 📋 提交前检查清单

- [x] 所有代码无语法错误
- [x] 测试文件已整理归档
- [x] 编译缓存已清理
- [x] 文档已更新（README, QUICKSTART）
- [x] .gitignore 正确配置
- [x] 集成文档已添加

## 🚀 提交步骤

### 1. 查看改动状态
```bash
git status
```

### 2. 添加所有文件
```bash
# 添加新增和修改的文件
git add pkg/system/modules/qwen3_director.py
git add pkg/system/engine.py
git add pkg/system/initializer.py
git add README.md
git add QUICKSTART.md
git add docs/QWEN3VL_INTEGRATION.md
git add docs/CLEANUP_REPORT.md

# 删除废弃文件
git rm pkg/system/strategies/prompt_enhancer.py.deprecated

# 或一次性添加所有改动（推荐）
git add -A
```

### 3. 提交改动
```bash
# 使用预先准备的提交信息
git commit -F COMMIT_MESSAGE.txt

# 或手动输入简短提交信息
git commit -m "feat: 集成 Qwen3-VL 多模态大脑 + 代码优化"
```

### 4. 推送到 GitHub
```bash
# 推送到主分支
git push origin main

# 或推送到其他分支
git push origin feature/qwen3vl-integration
```

## 📝 建议的分支策略

### 方案 1: 直接推送主分支（小型项目）
```bash
git checkout main
git add -A
git commit -F COMMIT_MESSAGE.txt
git push origin main
```

### 方案 2: 创建功能分支 + Pull Request（推荐）
```bash
# 创建并切换到新分支
git checkout -b feat/qwen3vl-integration

# 添加改动
git add -A
git commit -F COMMIT_MESSAGE.txt

# 推送分支
git push origin feat/qwen3vl-integration

# 然后在 GitHub 网页上创建 Pull Request
```

## 🏷️ 版本标签（可选）

如果这是一个重要版本，可以打标签：

```bash
# 打标签
git tag -a v2.0.0 -m "Qwen3-VL 多模态集成版本"

# 推送标签
git push origin v2.0.0

# 或推送所有标签
git push origin --tags
```

## 📦 推荐的 Git 工作流

```bash
# 1. 确保在正确的分支
git checkout main  # 或 develop

# 2. 拉取最新代码
git pull origin main

# 3. 创建功能分支
git checkout -b feat/qwen3vl-integration

# 4. 添加所有改动
git add -A

# 5. 提交
git commit -F COMMIT_MESSAGE.txt

# 6. 推送到远程
git push origin feat/qwen3vl-integration

# 7. 在 GitHub 上创建 Pull Request
# 8. 审查通过后合并到 main
```

## 🔍 验证推送成功

推送后检查：
1. 访问 GitHub 仓库页面
2. 确认所有文件已更新
3. 检查提交历史和提交信息
4. 验证新增文档是否正确显示

## ⚠️ 注意事项

1. **敏感信息检查**
   - 确保 `.env` 文件已在 `.gitignore` 中
   - 不要提交 API 密钥或密码
   - 检查日志文件是否包含敏感信息

2. **大文件检查**
   - `Forge/` 目录已在 `.gitignore` 中（正确）
   - `venv/` 目录已在 `.gitignore` 中（正确）
   - 图片和模型文件应该使用 Git LFS 或外部存储

3. **编译文件**
   - 已清理所有 `__pycache__` 和 `.pyc`
   - `.gitignore` 已正确配置防止再次提交

## 🎉 完成后

推送成功后，更新项目相关文档：
- 在 GitHub Releases 中创建新版本
- 更新项目 Wiki（如果有）
- 通知团队成员重大更新

---

**准备就绪！** 执行上述命令即可提交到 GitHub。
