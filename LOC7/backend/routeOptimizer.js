import express from 'express';
import { json } from 'body-parser';
import { computeOptimizedRoute } from './routeOptimizer';

const app = express();
app.use(json());

let orders = {}; // In-memory orders storage

// Create an order
app.post('/orders', (req, res) => {
  const order = req.body;
  if (!order.id) {
    return res.status(400).json({ error: 'Order must contain an id' });
  }
  orders[order.id] = order;
  res.status(201).json({ message: 'Order created', order });
});

// Retrieve an order
app.get('/orders/:id', (req, res) => {
  const order = orders[req.params.id];
  if (!order) {
    return res.status(404).json({ error: 'Order not found' });
  }
  res.json(order);
});

// Optimize route using the AI model
app.post('/optimize-route', async (req, res) => {
  const { orderIds } = req.body;
  if (!orderIds || !Array.isArray(orderIds)) {
    return res.status(400).json({ error: 'orderIds must be an array' });
  }
  
  // Gather order details from in-memory store
  const orderDetails = orderIds.map(id => orders[id]).filter(o => o);
  if (orderDetails.length === 0) {
    return res.status(400).json({ error: 'No valid orders found' });
  }
  
  try {
    const optimizedRoute = await computeOptimizedRoute(orderDetails);
    res.json({ optimizedRoute });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// Simulate tracking using mobile devices (dummy GPS data)
app.get('/tracking/:deviceId', (req, res) => {
  const dummyTrackingData = {
    deviceId: req.params.deviceId,
    latitude: 12.9716,
    longitude: 77.5946,
    timestamp: new Date().toISOString()
  };
  res.json(dummyTrackingData);
});

const PORT = process.env.PORT || 5500;
app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
});

const axios = require('axios');

// Change the port in the URL from 5000 to 5500
async function computeOptimizedRoute(orders) {
  try {
    const response = await axios.post('http://localhost:5500/optimize', { orders });
    return response.data.optimizedRoute;
  } catch (error) {
    throw new Error('Failed to optimize route: ' + error.message);
  }
}

module.exports = { computeOptimizedRoute };