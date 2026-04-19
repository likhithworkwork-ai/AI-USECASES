import copy

# --- Existing content from T1 (Board representation and basic validation) ---
# This function is assumed to be part of the core logic based on T1's output.
# It checks if placing 'num' at (row, col) is valid according to Sudoku rules.
# Assumes 'num' is not 0.
def _is_valid_placement(board, row, col, num):
    """
    Checks if placing 'num' at (row, col) is valid according to Sudoku rules.
    
    Args:
        board: A 9x9 Sudoku board (2D list).
        row: The row index (0-8).
        col: The column index (0-8).
        num: The number to check for placement (1-9).

    Returns:
        True if the placement is valid, False otherwise.
    """
    # Check row
    for x in range(9):
        if board[row][x] == num:
            return False

    # Check column
    for x in range(9):
        if board[x][col] == num:
            return False

    # Check 3x3 box
    start_row = row - row % 3
    start_col = col - col % 3
    for i in range(3):
        for j in range(3):
            if board[i + start_row][j + start_col] == num:
                return False
    return True

# --- New content for T3 (Sudoku Solver) ---

def _find_empty(board):
    """
    Finds the next empty cell (represented by 0) on the board.

    Args:
        board: A 9x9 Sudoku board (2D list).

    Returns:
        A tuple (row, col) of the empty cell, or None if no empty cells.
    """
    for r in range(9):
        for c in range(9):
            if board[r][c] == 0:
                return (r, c)
    return None

def solve_sudoku(board):
    """
    Solves a Sudoku puzzle using a backtracking algorithm.

    This function attempts to fill in empty cells (represented by 0)
    on the given Sudoku board. It modifies the board in-place.

    Args:
        board: A 9x9 Sudoku board (2D list of integers, 0 for empty cells).

    Returns:
        The solved 9x9 Sudoku board (2D list) if a solution exists.
        Returns None if no solution can be found for the given board.
    """
    # Find the next empty cell
    find = _find_empty(board)
    if not find:
        # No empty cells left, the board is solved
        return board

    row, col = find

    # Try numbers from 1 to 9
    for num in range(1, 10):
        if _is_valid_placement(board, row, col, num):
            # If the number is valid, place it
            board[row][col] = num

            # Recursively try to solve the rest of the board
            if solve_sudoku(board):
                return board  # A solution was found down this path

            # If the recursive call did not lead to a solution, backtrack:
            # Reset the cell to 0 and try the next number
            board[row][col] = 0

    # If no number from 1-9 leads to a solution for this cell,
    # then no solution exists for the current board state
    return None
