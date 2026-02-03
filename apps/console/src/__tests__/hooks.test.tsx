/**
 * Frontend Tests - API Hooks
 * 
 * Tests for React Query hooks that fetch real data.
 */

import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactNode } from 'react';
import {
  useMemories,
  useMemory,
  useAnalytics,
  useMemoryStats,
  useApiKeys,
  useServiceStatus,
  useHealthStatus,
  useComplianceReport,
} from '@/lib/hooks';
import { api } from '@/lib/api';

// Mock the API module
jest.mock('@/lib/api', () => ({
  api: {
    getMemories: jest.fn(),
    getMemory: jest.fn(),
    getAnalytics: jest.fn(),
    getMemoryStats: jest.fn(),
    getApiKeys: jest.fn(),
    getServiceStatus: jest.fn(),
    getHealth: jest.fn(),
    getComplianceReport: jest.fn(),
    deleteMemory: jest.fn(),
    createApiKey: jest.fn(),
    deleteApiKey: jest.fn(),
  },
}));

const mockedApi = api as jest.Mocked<typeof api>;

// Create a wrapper with QueryClient
function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
      },
    },
  });

  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        {children}
      </QueryClientProvider>
    );
  };
}

describe('API Hooks', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('useMemories', () => {
    it('should fetch memories successfully', async () => {
      const mockData = {
        memories: [
          { 
            id: 'mem_1', 
            type: 'image' as const, 
            tags: ['test'], 
            timestamp: '2024-01-01',
            metadata: {},
          },
          { 
            id: 'mem_2', 
            type: 'video' as const, 
            tags: ['demo'], 
            timestamp: '2024-01-02',
            metadata: {},
          },
        ],
        total: 2,
        page: 1,
        pages: 1,
      };

      mockedApi.getMemories.mockResolvedValue(mockData);

      const { result } = renderHook(() => useMemories(), {
        wrapper: createWrapper(),
      });

      // Initially loading
      expect(result.current.isLoading).toBe(true);

      // Wait for data
      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockData);
      expect(mockedApi.getMemories).toHaveBeenCalledTimes(1);
    });

    it('should return demo data when API fails', async () => {
      const error = new Error('Network error');
      mockedApi.getMemories.mockRejectedValue(error);

      const { result } = renderHook(() => useMemories(), {
        wrapper: createWrapper(),
      });

      // Hook should succeed with demo data instead of failing
      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toBeDefined();
      expect(result.current.data!.memories.length).toBeGreaterThan(0);
    });

    it('should pass params to API', async () => {
      mockedApi.getMemories.mockResolvedValue({
        memories: [],
        total: 0,
        page: 1,
        pages: 0,
      });

      const params = { page: 2, limit: 10, search: 'test' };

      renderHook(() => useMemories(params), {
        wrapper: createWrapper(),
      });

      await waitFor(() => {
        expect(mockedApi.getMemories).toHaveBeenCalledWith(params);
      });
    });
  });

  describe('useMemory', () => {
    it('should fetch single memory by id', async () => {
      const mockMemory = {
        id: 'mem_1',
        type: 'image' as const,
        tags: ['test'],
        timestamp: '2024-01-01',
        metadata: {},
      };

      mockedApi.getMemory.mockResolvedValue(mockMemory);

      const { result } = renderHook(() => useMemory('mem_1'), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockMemory);
      expect(mockedApi.getMemory).toHaveBeenCalledWith('mem_1');
    });

    it('should not fetch when id is empty', async () => {
      renderHook(() => useMemory(''), {
        wrapper: createWrapper(),
      });

      // Give it time to potentially make a call
      await new Promise((resolve) => setTimeout(resolve, 100));

      expect(mockedApi.getMemory).not.toHaveBeenCalled();
    });
  });

  describe('useAnalytics', () => {
    it('should fetch analytics data', async () => {
      const mockAnalytics = {
        memoriesCount: 1000,
        queriesCount: 5000,
        storageUsed: 1024 * 1024 * 100, // 100 MB
        activeUsers: 50,
        timeSeries: [
          { date: '2024-01-01', memories: 100, queries: 500 },
          { date: '2024-01-02', memories: 150, queries: 600 },
        ],
      };

      mockedApi.getAnalytics.mockResolvedValue(mockAnalytics);

      const { result } = renderHook(() => useAnalytics(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockAnalytics);
    });

    it('should pass granularity param', async () => {
      mockedApi.getAnalytics.mockResolvedValue({
        memoriesCount: 0,
        queriesCount: 0,
        storageUsed: 0,
        activeUsers: 0,
        timeSeries: [],
      });

      renderHook(() => useAnalytics({ granularity: 'week' }), {
        wrapper: createWrapper(),
      });

      await waitFor(() => {
        expect(mockedApi.getAnalytics).toHaveBeenCalledWith({ granularity: 'week' });
      });
    });
  });

  describe('useMemoryStats', () => {
    it('should fetch memory statistics', async () => {
      const mockStats = {
        total: 5000,
        byType: { image: 4000, video: 1000 },
        byDay: [{ date: '2024-01-01', count: 100 }],
        avgEmbeddingDimension: 768,
      };

      mockedApi.getMemoryStats.mockResolvedValue(mockStats);

      const { result } = renderHook(() => useMemoryStats(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockStats);
    });
  });

  describe('useApiKeys', () => {
    it('should fetch API keys', async () => {
      const mockKeys = [
        { id: 'key_1', name: 'Production', keyPrefix: 'bt_prod_', permissions: ['read', 'write'], createdAt: '2024-01-01' },
        { id: 'key_2', name: 'Development', keyPrefix: 'bt_dev_', permissions: ['read'], createdAt: '2024-01-02' },
      ];

      mockedApi.getApiKeys.mockResolvedValue(mockKeys);

      const { result } = renderHook(() => useApiKeys(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockKeys);
    });
  });

  describe('useServiceStatus', () => {
    it('should fetch service status and merge with demo data', async () => {
      const mockServices = [
        { name: 'API Gateway', status: 'up' as const, latency: 12, lastCheck: '2024-01-01' },
      ];

      mockedApi.getServiceStatus.mockResolvedValue(mockServices);

      const { result } = renderHook(() => useServiceStatus(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      // Should include API Gateway with real status, plus demo data for other services
      expect(result.current.data).toBeDefined();
      expect(result.current.data!.length).toBeGreaterThan(1);
      expect(result.current.data![0]).toEqual(mockServices[0]);
    });

    it('should return demo data when API fails', async () => {
      mockedApi.getServiceStatus.mockRejectedValue(new Error('Network error'));

      const { result } = renderHook(() => useServiceStatus(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      // Should return demo data
      expect(result.current.data).toBeDefined();
      expect(result.current.data!.length).toBeGreaterThan(0);
    });
  });

  describe('useHealthStatus', () => {
    it('should fetch health status', async () => {
      const mockHealth = {
        status: 'healthy' as const,
        version: '1.0.0',
        uptime: 86400,
        timestamp: '2024-01-01T00:00:00Z',
      };

      mockedApi.getHealth.mockResolvedValue(mockHealth);

      const { result } = renderHook(() => useHealthStatus(), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockHealth);
    });
  });

  describe('useComplianceReport', () => {
    it('should fetch compliance report', async () => {
      const mockReport = {
        standard: 'SOC 2',
        status: 'compliant' as const,
        score: 95,
        controls: [
          { id: 'CC6.1', name: 'Access Controls', status: 'passed', findings: [] },
        ],
        generatedAt: '2024-01-01T00:00:00Z',
      };

      mockedApi.getComplianceReport.mockResolvedValue(mockReport);

      const { result } = renderHook(() => useComplianceReport({ standard: 'soc2' }), {
        wrapper: createWrapper(),
      });

      await waitFor(() => expect(result.current.isSuccess).toBe(true));

      expect(result.current.data).toEqual(mockReport);
    });
  });
});
