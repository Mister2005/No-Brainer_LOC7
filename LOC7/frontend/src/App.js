import React, { useState } from 'react';
import axios from 'axios';

function App() {
  const [orderID, setOrderID] = useState('');
  const [orders, setOrders] = useState([]);
  const [optimizedRoute, setOptimizedRoute] = useState([]);

  const handleAddOrder = async () => {
    if (!orderID) return;
    const newOrder = { id: orderID, details: `Order details for ${orderID}` };
    try {
      await axios.post('http://localhost:5500/orders', newOrder);
      setOrders([...orders, newOrder]);
      setOrderID('');
    } catch (error) {
      console.error(error);
    }
  };

  const handleOptimizeRoute = async () => {
    const orderIds = orders.map(o => o.id);
    try {
      const response = await axios.post('http://localhost:5500/optimize-route', { orderIds });
      setOptimizedRoute(response.data.optimizedRoute);
    } catch (error) {
      console.error(error);
    }
  };

  return (
    <div style={{ padding: '20px' }}>
      <h1>Urban Logistics Dashboard</h1>
      <div>
        <input
          type="text"
          value={orderID}
          onChange={(e) => setOrderID(e.target.value)}
          placeholder="Enter Order ID"
        />
        <button onClick={handleAddOrder}>Add Order</button>
      </div>

      <h2>Orders</h2>
      <ul>
        {orders.map(order => (
          <li key={order.id}>{order.id}: {order.details}</li>
        ))}
      </ul>

      <button onClick={handleOptimizeRoute}>Optimize Route</button>

      <h2>Optimized Route</h2>
      <ol>
        {optimizedRoute.map((order, idx) => (
          <li key={idx}>{order.id}: {order.details}</li>
        ))}
      </ol>
    </div>
  );
}

export default App;