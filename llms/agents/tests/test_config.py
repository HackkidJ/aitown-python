# test_config.py
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载.env
env_path = Path(__file__).parent / '.env'
print(f"查找.env文件: {env_path}")
print(f"文件存在: {env_path.exists()}")

load_dotenv(env_path)

print("\n环境变量值:")
print(f"DEFAULT_MODEL_TYPE = {os.getenv('DEFAULT_MODEL_TYPE')}")
print(f"QWEN_API_KEY = {'已设置' if os.getenv('QWEN_API_KEY') else '未设置'}")
print(f"QWEN_BASE_URL = {os.getenv('QWEN_BASE_URL')}")
print(f"QWEN_DEFAULT_MODEL = {os.getenv('QWEN_DEFAULT_MODEL')}")