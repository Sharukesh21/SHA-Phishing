from app import create_app
app = create_app('development')
with app.app_context():
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        print(f"{str(rule.methods).ljust(35)} {rule.rule}")
