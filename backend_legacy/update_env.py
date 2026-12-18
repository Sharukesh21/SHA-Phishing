import re

env_file = '.env'
with open(env_file, 'r', encoding='utf-8') as f:
    content = f.read()

new_keys = '''SECRET_KEY=1ef62c7ea9425725bac269c124f9a97bc6362a2020b31e1b8a8f0bbc06fc33e9
JWT_SECRET_KEY=685aa74b7751c4829268cf91c3d621dd3d9e450ec1b33ba759a9bc1acb0babfd
ADMIN_EMAIL=test@aegis.com
'''

# Inject before the Flask section if not already present
if 'SECRET_KEY=' not in content:
    content = new_keys + content
else:
    content = re.sub(r'SECRET_KEY=.*', 'SECRET_KEY=1ef62c7ea9425725bac269c124f9a97bc6362a2020b31e1b8a8f0bbc06fc33e9', content)
    content = re.sub(r'JWT_SECRET_KEY=.*', 'JWT_SECRET_KEY=685aa74b7751c4829268cf91c3d621dd3d9e450ec1b33ba759a9bc1acb0babfd', content)

if 'ADMIN_EMAIL=' not in content:
    content += '\nADMIN_EMAIL=test@aegis.com\n'

with open(env_file, 'w', encoding='utf-8') as f:
    f.write(content)
print('Keys injected into .env')
