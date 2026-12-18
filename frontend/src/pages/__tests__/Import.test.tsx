import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {beforeEach, describe, expect, it, vi} from 'vitest';
import {AppStateProvider} from '../../state';
import {ImportPage} from '../Import';

const apiMock = vi.fn();

vi.mock('../../api/client', () => ({
  api: (...args: unknown[]) => apiMock(...args),
  waitForJob: vi.fn(),
}));

describe('PDF import review', () => {
  beforeEach(() => {
    apiMock.mockReset();
    localStorage.clear();
  });

  it('requires warning acceptance before confirmation', async () => {
    apiMock
      .mockResolvedValueOnce([{id: 'account-1', name: 'Cheque account'}])
      .mockResolvedValueOnce({
        import: {
          id: 'import-1',
          adapter_id: 'standard-bank-pdf',
          new_count: 1,
          duplicate_count: 0,
          error_count: 0,
          row_count: 1,
        },
        sample_rows: [
          {
            id: 'row-1',
            row_number: 1,
            state: 'new',
            raw: {'Source Page': 1, 'Extraction Confidence': 'check'},
            parsed: {posted_on: '2026-12-01', description: 'CARD PURCHASE'},
            error_code: null,
          },
        ],
        warning_count: 1,
        ocr_used: true,
      });

    const user = userEvent.setup();
    render(<AppStateProvider><ImportPage /></AppStateProvider>);

    const account = await screen.findByLabelText('Account');
    await user.upload(screen.getByLabelText(/Drop your statement here/), new File(['%PDF-test'], 'statement.pdf', {type: 'application/pdf'}));
    fireEvent.change(account, {target: {value: 'account-1'}});
    expect(account).toHaveValue('account-1');
    fireEvent.submit(screen.getByRole('button', {name: 'Create preview'}).closest('form')!);

    expect(await screen.findByText('OCR used')).toBeInTheDocument();
    const confirm = screen.getByRole('button', {name: 'Confirm import'});
    expect(confirm).toBeDisabled();

    await user.click(screen.getByRole('checkbox', {name: /I compared the warning rows/}));
    expect(confirm).toBeEnabled();
  });

  it('sends corrected values in cents and clears the row warning', async () => {
    const warningRow = {
      id: 'row-1',
      row_number: 1,
      state: 'new',
      raw: {'Source Page': 2, 'Extraction Confidence': 'check'},
      parsed: {
        posted_on: '2026-12-01',
        description: 'CARD PURCH4SE',
        amount_cents: -4500,
        balance_cents: 95500,
      },
      error_code: null,
    };
    const correctedRow = {
      ...warningRow,
      raw: {'Source Page': 2, 'Extraction Confidence': 'corrected'},
      parsed: {...warningRow.parsed, description: 'CARD PURCHASE', amount_cents: -4750},
    };
    apiMock
      .mockResolvedValueOnce([{id: 'account-1', name: 'Cheque account'}])
      .mockResolvedValueOnce({
        import: {id: 'import-1', adapter_id: 'standard-bank-pdf', new_count: 1, duplicate_count: 0, error_count: 0, row_count: 1},
        sample_rows: [warningRow],
        warning_count: 1,
        ocr_used: true,
      })
      .mockResolvedValueOnce(correctedRow)
      .mockResolvedValueOnce({items: [correctedRow], total: 1, page: 1, page_size: 20});

    const user = userEvent.setup();
    render(<AppStateProvider><ImportPage /></AppStateProvider>);
    const account = await screen.findByLabelText('Account');
    await user.upload(screen.getByLabelText(/Drop your statement here/), new File(['%PDF-test'], 'statement.pdf', {type: 'application/pdf'}));
    fireEvent.change(account, {target: {value: 'account-1'}});
    fireEvent.submit(screen.getByRole('button', {name: 'Create preview'}).closest('form')!);

    await user.click(await screen.findByRole('button', {name: 'Edit'}));
    const description = screen.getByLabelText('Description');
    await user.clear(description);
    await user.type(description, 'CARD PURCHASE');
    const amount = screen.getByLabelText('Amount in rand');
    await user.clear(amount);
    await user.type(amount, '-47.50');
    await user.click(screen.getByRole('button', {name: 'Save correction'}));

    await waitFor(() => expect(apiMock).toHaveBeenCalledWith('/imports/import-1/rows/row-1', {
      method: 'PATCH',
      body: JSON.stringify({posted_on: '2026-12-01', description: 'CARD PURCHASE', amount_cents: -4750, balance_cents: 95500}),
    }));
    expect(await screen.findByText('corrected')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Confirm import'})).toBeEnabled();
  });

  it('discards an unconfirmed preview and returns to upload', async () => {
    apiMock
      .mockResolvedValueOnce([{id: 'account-1', name: 'Cheque account'}])
      .mockResolvedValueOnce({
        import: {id: 'import-1', adapter_id: 'generic', new_count: 1, duplicate_count: 0, error_count: 0, row_count: 1},
        sample_rows: [],
        warning_count: 0,
        ocr_used: false,
      })
      .mockResolvedValueOnce(undefined);

    const user = userEvent.setup();
    render(<AppStateProvider><ImportPage /></AppStateProvider>);
    const account = await screen.findByLabelText('Account');
    await user.upload(screen.getByLabelText(/Drop your statement here/), new File(['Date,Description,Amount'], 'statement.csv', {type: 'text/csv'}));
    fireEvent.change(account, {target: {value: 'account-1'}});
    fireEvent.submit(screen.getByRole('button', {name: 'Create preview'}).closest('form')!);

    await user.click(await screen.findByRole('button', {name: 'Discard preview'}));
    await waitFor(() => expect(apiMock).toHaveBeenCalledWith('/imports/import-1', {method: 'DELETE'}));
    expect(await screen.findByText('Preview discarded. You can upload the file again.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Create preview'})).toBeInTheDocument();
  });

  it('loads later pages and can filter to warning rows', async () => {
    const row = {
      id: 'row-21', row_number: 21, state: 'new', raw: {'Extraction Confidence': 'high'},
      parsed: {posted_on: '2026-12-02', description: 'SECOND PAGE'}, error_code: null,
    };
    const warningRow = {
      ...row, id: 'row-warning', row_number: 30,
      raw: {'Source Page': 3, 'Extraction Confidence': 'check'},
      parsed: {posted_on: '2026-12-03', description: 'WARNING ROW'},
    };
    apiMock
      .mockResolvedValueOnce([{id: 'account-1', name: 'Cheque account'}])
      .mockResolvedValueOnce({
        import: {id: 'import-1', adapter_id: 'standard-bank-pdf', new_count: 41, duplicate_count: 0, error_count: 0, row_count: 41},
        sample_rows: [], warning_count: 1, ocr_used: false,
      })
      .mockResolvedValueOnce({items: [row], total: 41, page: 2, page_size: 20})
      .mockResolvedValueOnce({items: [warningRow], total: 1, page: 1, page_size: 20});

    const user = userEvent.setup();
    render(<AppStateProvider><ImportPage /></AppStateProvider>);
    const account = await screen.findByLabelText('Account');
    await user.upload(screen.getByLabelText(/Drop your statement here/), new File(['%PDF-test'], 'statement.pdf', {type: 'application/pdf'}));
    fireEvent.change(account, {target: {value: 'account-1'}});
    fireEvent.submit(screen.getByRole('button', {name: 'Create preview'}).closest('form')!);

    await user.click(await screen.findByRole('button', {name: 'Next'}));
    expect(await screen.findByText('SECOND PAGE')).toBeInTheDocument();
    expect(screen.getByText('Page 2 of 3')).toBeInTheDocument();
    expect(apiMock).toHaveBeenCalledWith('/imports/import-1/rows?page=2&page_size=20');

    await user.click(screen.getByRole('checkbox', {name: 'Show warning rows only'}));
    expect(await screen.findByText('WARNING ROW')).toBeInTheDocument();
    expect(screen.getByText('Page 1 of 1')).toBeInTheDocument();
    expect(apiMock).toHaveBeenCalledWith('/imports/import-1/rows?page=1&page_size=20&warnings_only=true');
  });
});
