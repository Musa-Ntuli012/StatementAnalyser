import {render} from '@testing-library/react';
import axe from 'axe-core';
import {MemoryRouter} from 'react-router-dom';
import {describe,expect,it} from 'vitest';
import {Auth} from '../Auth';

describe('baseline accessibility', () => {
  it('has no automatically detectable serious violations on login', async () => {
    render(<MemoryRouter><Auth /></MemoryRouter>);
    const result = await axe.run(document.body, {
      rules: { 'color-contrast': { enabled: false } },
    });
    const serious = result.violations.filter(
      (violation) => violation.impact === 'serious' || violation.impact === 'critical',
    );
    expect(serious).toEqual([]);
  });
});
