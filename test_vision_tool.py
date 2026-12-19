import sys
sys.path.insert(0, '/home/sahitwik/Public/andaaz-se/backend')

from app.bedrock_vision_tool import inspect_cooking_frame

result = inspect_cooking_frame(12.0, "/home/sahitwik/Public/andaaz-se/cooking_frame.jpg")
print(result)
