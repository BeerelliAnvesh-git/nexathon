import { Button } from "@/components/ui/button"

type TablePaginationProps = {
  totalItems: number
  pageSize: number
  currentPage: number
  onPageChange: (page: number) => void
}

export function TablePagination({
  totalItems,
  pageSize,
  currentPage,
  onPageChange,
}: TablePaginationProps) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize))
  const from = totalItems === 0 ? 0 : (currentPage - 1) * pageSize + 1
  const to = Math.min(currentPage * pageSize, totalItems)

  return (
    <div className="mt-3 flex items-center justify-between gap-2">
      <span className="text-muted-foreground text-xs">
        Showing {from}-{to} of {totalItems}
      </span>
      <div className="flex items-center gap-1">
        <Button
          size="sm"
          variant="outline"
          disabled={currentPage <= 1}
          onClick={() => onPageChange(currentPage - 1)}
        >
          Previous
        </Button>
        <span className="text-muted-foreground min-w-20 text-center text-xs">
          Page {currentPage} / {totalPages}
        </span>
        <Button
          size="sm"
          variant="outline"
          disabled={currentPage >= totalPages}
          onClick={() => onPageChange(currentPage + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  )
}
