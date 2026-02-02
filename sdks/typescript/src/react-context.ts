/**
 * React Context for Backtrack Client
 */

import { createContext, useContext } from 'react';
import type { BacktrackClient } from './client';

const BacktrackContext = createContext<BacktrackClient | null>(null);

/**
 * Create a Backtrack context provider.
 *
 * @example
 * ```tsx
 * const client = new BacktrackClient({ apiKey: 'bt_...' });
 * const { Provider } = createBacktrackContext();
 *
 * function App() {
 *   return (
 *     <Provider value={client}>
 *       <Dashboard />
 *     </Provider>
 *   );
 * }
 * ```
 */
export function createBacktrackContext() {
  return {
    Provider: BacktrackContext.Provider,
    Consumer: BacktrackContext.Consumer,
  };
}

/**
 * Hook to get the Backtrack client from context.
 *
 * @example
 * ```tsx
 * function MyComponent() {
 *   const client = useBacktrack();
 *   // Use client...
 * }
 * ```
 */
export function useBacktrack(): BacktrackClient {
  const client = useContext(BacktrackContext);
  if (!client) {
    throw new Error(
      'useBacktrack must be used within a BacktrackContext.Provider'
    );
  }
  return client;
}
