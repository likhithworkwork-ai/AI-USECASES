class SudokuGame:
    def __init__(self, initial_puzzle):
        # Validate initial_puzzle format (basic check)
        if not isinstance(initial_puzzle, list) or len(initial_puzzle) != 9 or \
           any(not isinstance(row, list) or len(row) != 9 for row in initial_puzzle):
            raise ValueError("initial_puzzle must be a 9x9 list of lists.")

        self.initial_puzzle = [row[:] for row in initial_puzzle] # Store original puzzle
        self.current_board = [row[:] for row in initial_puzzle]  # Player's working board

    def _is_valid_placement(self, board, row, col, num):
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

    def place_number(self, row, col, num):
        """
        Places a number on the board if valid.
        Returns (True, message) on success, (False, message) on failure.
        """
        if not (0 <= row < 9 and 0 <= col < 9):
            return False, "Invalid row or column. Must be between 1 and 9 (0-indexed)."
        if not (1 <= num <= 9):
            return False, "Invalid number. Must be between 1 and 9."
        if self.initial_puzzle[row][col] != 0:
            return False, "Cannot change a pre-filled number."

        if self._is_valid_placement(self.current_board, row, col, num):
            self.current_board[row][col] = num
            return True, f"Number {num} placed at ({row+1}, {col+1})."
        else:
            return False, f"Invalid placement of {num} at ({row+1}, {col+1}) according to Sudoku rules."

    def remove_number(self, row, col):
        """
        Removes a number from the board if it's not part of the initial puzzle.
        Returns (True, message) on success, (False, message) on failure.
        """
        if not (0 <= row < 9 and 0 <= col < 9):
            return False, "Invalid row or column. Must be between 1 and 9 (0-indexed)."
        if self.initial_puzzle[row][col] != 0:
            return False, "Cannot remove a pre-filled number."
        
        if self.current_board[row][col] != 0:
            self.current_board[row][col] = 0
            return True, f"Number removed from ({row+1}, {col+1})."
        else:
            return False, f"Cell ({row+1}, {col+1}) is already empty."

    def is_game_won(self):
        """
        Checks if the game is won (all cells filled and valid).
        """
        # 1. Check if all cells are filled
        for r in range(9):
            for c in range(9):
                if self.current_board[r][c] == 0:
                    return False
        
        # 2. If all cells are filled, check if the entire board is valid
        # This involves checking every row, column, and 3x3 box.
        # A simpler way is to use the _is_valid_placement logic for every cell.
        # Create a temporary board to avoid modifying the actual game board during validation.
        temp_board = [row[:] for row in self.current_board]
        
        for r in range(9):
            for c in range(9):
                num = temp_board[r][c]
                # Temporarily set the cell to 0 to check if 'num' is valid *at that position*
                # without conflicting with itself.
                temp_board[r][c] = 0 
                if not self._is_valid_placement(temp_board, r, c, num):
                    return False # Invalid board state
                temp_board[r][c] = num # Put it back
        return True

    def get_board(self):
        """Returns a copy of the current game board."""
        return [row[:] for row in self.current_board]

    def get_initial_puzzle(self):
        """Returns a copy of the initial puzzle board."""
        return [row[:] for row in self.initial_puzzle]
