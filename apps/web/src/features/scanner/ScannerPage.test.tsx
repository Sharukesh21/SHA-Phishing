import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ScannerPage } from './ScannerPage';

describe('ScannerPage security & validation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('rejects invalid URLs without calling fetch', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    render(
      <MemoryRouter>
        <ScannerPage />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByPlaceholderText('https://example.com/login'), {
      target: { value: 'javascript:alert(1)' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Scan URL' }));

    expect(screen.getByRole('alert')).toHaveTextContent('Enter a valid http(s) URL');
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('escapes untrusted XSS payloads in scan results', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({
          verdict: 'malicious',
          risk_score: 95,
          indicators: ['<script>alert("xss")</script>'],
        }),
      }),
    );

    render(
      <MemoryRouter>
        <ScannerPage />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByPlaceholderText('https://example.com/login'), {
      target: { value: 'https://evil.example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Scan URL' }));

    await waitFor(() => {
      expect(screen.getByText('<script>alert("xss")</script>')).toBeInTheDocument();
    });
  });
});
