import { post } from 'axios';

// This function calls the AI model service hosted on Flask.
// Ensure the AI model is running (default on port 5000)
async function computeOptimizedRoute(orders) {
  try {
    const response = await post('http://localhost:5500/optimize', { orders });
    return response.data.optimizedRoute;
  } catch (error) {
    throw new Error('Failed to optimize route: ' + error.message);
  }
}

export default { computeOptimizedRoute };