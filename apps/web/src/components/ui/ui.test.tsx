import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Button, Input, StatusBadge, RiskMeter, EmptyState, ErrorState } from './index';

describe('Enterprise Design System UI', () => {
  it('renders Button with loading state', () => {
    render(<Button isLoading>Scanning</Button>);
    const btn = screen.getByRole('button', { name: 'Scanning' });
    expect(btn).toBeDisabled();
  });

  it('renders Input with error message', () => {
    render(<Input label="Email" error="Invalid email" />);
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('Invalid email');
  });

  it('renders StatusBadge and RiskMeter', () => {
    render(
      <>
        <StatusBadge status="malicious" />
        <RiskMeter score={85} />
      </>,
    );
    expect(screen.getByText('malicious')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '85');
  });

  it('renders EmptyState and ErrorState with retry', () => {
    const onRetry = vi.fn();
    render(
      <>
        <EmptyState title="No scans" description="Run a scan to see results." />
        <ErrorState message="Network timeout" onRetry={onRetry} />
      </>,
    );
    expect(screen.getByText('No scans')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
