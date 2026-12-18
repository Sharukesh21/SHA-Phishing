from app import create_app
app = create_app()
with app.test_client() as client:
    response = client.get('/api/reports/stats')
    print("STATUS:", response.status_code)
    print("DATA:", response.json)
