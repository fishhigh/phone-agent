#!/bin/bash
# ============================================
#  小V手机助手 一键部署脚本
#  在 Termux 中运行: bash install.sh
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}  小V手机助手 (Phone Agent) 安装程序${NC}"
echo -e "${GREEN}======================================${NC}"
echo ""

# ---- 1. 安装依赖 ----
echo -e "${YELLOW}[1/5]${NC} 安装 Termux 依赖包..."
pkg update -y
pkg install -y python python-pip openssh termux-api termux-api-static

# ---- 2. 部署 Agent 代码 ----
echo -e "${YELLOW}[2/5]${NC} 部署 Agent 代码..."
mkdir -p ~/.termux/bin
cp agent.py access_tools.py ~/phone-agent/
chmod +x ~/phone-agent/agent.py

# 创建启动命令
cat > ~/.termux/bin/phone-agent << 'SCRIPT'
#!/bin/bash
exec python3 ~/phone-agent/agent.py
SCRIPT
chmod +x ~/.termux/bin/phone-agent

echo -e "${GREEN}  ✓ Agent 代码已部署到 ~/phone-agent/${NC}"
echo -e "${GREEN}  ✓ 启动命令 'phone-agent' 已就绪${NC}"

# ---- 3. 配置 API Key ----
echo -e "${YELLOW}[3/5]${NC} 配置 DeepSeek API Key..."
echo ""
echo -e "  前往 ${RED}https://platform.deepseek.com${NC} 注册并创建 API Key"
echo -e "  (新用户赠送 500 万 token)"
echo ""
read -rp "  请输入你的 DeepSeek API Key: " api_key

if [ -n "$api_key" ]; then
    mkdir -p ~/.phone-agent
    echo "$api_key" > ~/.phone-agent/api_key
    chmod 600 ~/.phone-agent/api_key
    echo -e "${GREEN}  ✓ API Key 已保存${NC}"
else
    echo -e "${YELLOW}  ⚠ 跳过，稍后可手动写入 ~/.phone-agent/api_key${NC}"
fi

# ---- 4. 安装 AccessService APK ----
echo -e "${YELLOW}[4/5]${NC} 安装无障碍服务 APK..."

APK_PATH="$HOME/phone-agent/AccessService/app/build/outputs/apk/debug/app-debug.apk"

if [ -f "AccessService/release/app-debug.apk" ]; then
    # 预编译 APK
    cp AccessService/release/app-debug.apk /sdcard/Download/AccessService.apk
    echo -e "${GREEN}  ✓ APK 已复制到 /sdcard/Download/AccessService.apk${NC}"
    echo -e "  ${YELLOW}请手动点击安装，然后去 设置→无障碍→AccessService Agent 开启服务${NC}"
elif command -v gradle &>/dev/null || [ -f ~/AccessService/gradlew ]; then
    echo -e "  ${YELLOW}正在编译 APK...${NC}"
    cd AccessService
    chmod +x gradlew
    ./gradlew assembleDebug 2>&1 | tail -5
    cd ..
    if [ -f "$APK_PATH" ]; then
        cp "$APK_PATH" /sdcard/Download/AccessService.apk
        echo -e "${GREEN}  ✓ APK 已编译并复制到 /sdcard/Download/AccessService.apk${NC}"
        echo -e "  ${YELLOW}请手动点击安装，然后去 设置→无障碍→AccessService Agent 开启服务${NC}"
    else
        echo -e "${RED}  ✗ 编译失败，请手动编译 AccessService/${NC}"
    fi
else
    echo -e "${YELLOW}  ⚠ 未检测到 Gradle/Android SDK，无法自动编译 APK${NC}"
    echo -e "  ${YELLOW}  请将 AccessService/ 复制到电脑上用 Android Studio 编译${NC}"
    echo -e "  ${YELLOW}  或参考 AccessService/ 目录中的源码自行构建${NC}"
fi

# ---- 5. 启用保活 ----
echo -e "${YELLOW}[5/5]${NC} 后续手配步骤..."
echo ""
echo -e "  ${RED}请手动完成以下配置以确保后台稳定运行：${NC}"
echo ""
echo -e "  1. ${GREEN}安装并开启无障碍服务${NC}"
echo -e "     → 点击 APK 安装 → 设置 → 辅助功能/无障碍 → AccessService Agent → 开启"
echo ""
echo -e "  2. ${GREEN}电池优化（防杀后台）${NC}"
echo -e "     → 设置 → 电池 → 后台耗电管理"
echo -e "     → Termux + Termux:API + AccessService Agent → 允许后台高耗电"
echo -e "     → 电池优化 → 不优化这三个 App"
echo ""
echo -e "  3. ${GREEN}锁定最近任务卡片${NC}"
echo -e "     → 打开 Termux → 最近任务 → 长按卡片 → 锁定"
echo ""
echo -e "  4. ${GREEN}开发者选项${NC}"
echo -e "     → 后台进程限制 → 标准限制"
echo ""
echo -e "${GREEN}======================================${NC}"
echo -e "${GREEN}  安装完成！${NC}"
echo -e "${GREEN}  在 Termux 中输入 phone-agent 启动${NC}"
echo -e "${GREEN}======================================${NC}"
