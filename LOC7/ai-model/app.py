from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/optimize', methods=['POST'])
def optimize_route():
    data = request.get_json()
    orders = data.get('orders', [])
    
    # Dummy optimization: simply sort orders by their id.
    optimized = sorted(orders, key=lambda x: x.get('id'))
    return jsonify({"optimizedRoute": optimized})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5500)