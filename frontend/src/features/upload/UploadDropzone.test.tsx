import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderApp } from '../../test/render'
import { useWorkflowStore } from '../../stores/workflowStore'
import { UploadDropzone } from './UploadDropzone'

const mutateAsync = vi.hoisted(() => vi.fn())
vi.mock('../../hooks/useWorkflowApi', () => ({ useUploadDataset: () => ({ mutateAsync }) }))

describe('UploadDropzone', () => {
  beforeEach(() => {
    mutateAsync.mockReset()
    useWorkflowStore.getState().clearSession()
  })

  it('reports spoofed workbook content before transport', async () => {
    renderApp(<UploadDropzone />)
    fireEvent.change(screen.getByLabelText('Choose datasets'), { target: { files: [new File(['not zip'], 'sales.xlsx')] } })
    expect(await screen.findByText(/not an Excel workbook/i)).toBeInTheDocument()
    expect(mutateAsync).not.toHaveBeenCalled()
  })

  it('uploads a valid CSV and stores its bounded preview', async () => {
    mutateAsync.mockResolvedValue({ upload_id: 'up_123456789012345678901234', filename: 'sales.csv', format: 'csv', size_bytes: 24, checksum: 'abc' })
    renderApp(<UploadDropzone />)
    fireEvent.change(screen.getByLabelText('Choose datasets'), { target: { files: [new File(['Region,Revenue\nNorth,10'], 'sales.csv')] } })
    expect(await screen.findByText(/dataset is ready/i)).toBeInTheDocument()
    await waitFor(() => expect(useWorkflowStore.getState().previews.up_123456789012345678901234?.columns).toEqual(['Region', 'Revenue']))
  })
})
