import { tr } from '../data/i18n'

const STATUS_STYLES = {
  pending: {
    label: 'Pending review',
    bg: '#FCF6E8',
    text: '#7A4F0B',
    border: '#E8CE92',
  },
  pending_review: {
    label: 'Pending cardiologist review',
    bg: '#FCF6E8',
    text: '#7A4F0B',
    border: '#E8CE92',
  },
  confirmed_for_review: {
    label: 'Confirmed for review',
    bg: '#EAF2F7',
    text: '#17324D',
    border: '#C6D8E4',
  },
  marked_noise: {
    label: 'Marked as noise',
    bg: '#F2F4F6',
    text: '#4B5760',
    border: '#D0D8DE',
  },
  needs_further_review: {
    label: 'Needs further review',
    bg: '#FAEEEE',
    text: '#8C2F2F',
    border: '#E4BDBD',
  },
  edited_by_reviewer: {
    label: 'Edited by reviewer',
    bg: '#EAF2F7',
    text: '#17324D',
    border: '#C6D8E4',
  },
  approved: {
    label: 'Approved',
    bg: '#EEF6F2',
    text: '#285C43',
    border: '#BDD8C9',
  },
  requires_reprocessing: {
    label: 'Requires reprocessing',
    bg: '#FAEEEE',
    text: '#8C2F2F',
    border: '#E4BDBD',
  },
  processed: {
    label: 'Processed',
    bg: '#EEF6F2',
    text: '#285C43',
    border: '#BDD8C9',
  },
  selected: {
    label: 'Ready to process',
    bg: '#F5F7F8',
    text: '#5E6B75',
    border: '#D9E1E6',
  },
  error: {
    label: 'Error',
    bg: '#FAEEEE',
    text: '#8C2F2F',
    border: '#E4BDBD',
  },
  good: {
    label: 'Good (heuristic)',
    bg: '#EEF6F2',
    text: '#285C43',
    border: '#BDD8C9',
  },
  review_noise: {
    label: 'Flagged noisy',
    bg: '#FCF6E8',
    text: '#7A4F0B',
    border: '#E8CE92',
  },
  not_calculated: {
    label: 'Not calculated',
    bg: '#F5F7F8',
    text: '#5E6B75',
    border: '#D9E1E6',
  },
  with_technician: {
    label: 'With technician',
    bg: '#F5F7F8',
    text: '#4B5760',
    border: '#D0D8DE',
  },
  waiting_cardiologist: {
    label: 'Waiting for cardiologist',
    bg: '#EAF2F7',
    text: '#17324D',
    border: '#C6D8E4',
  },
}

export default function StatusBadge({ status, label }) {
  const style = STATUS_STYLES[status] || {
    label: status || 'Unknown',
    bg: '#F5F7F8',
    text: '#5E6B75',
    border: '#D9E1E6',
  }
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border whitespace-nowrap"
      style={{
        backgroundColor: style.bg,
        color: style.text,
        borderColor: style.border,
      }}
    >
      {tr(label || style.label)}
    </span>
  )
}
