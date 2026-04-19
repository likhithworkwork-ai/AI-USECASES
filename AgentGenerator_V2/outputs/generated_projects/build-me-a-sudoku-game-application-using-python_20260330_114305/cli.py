def display_board(board):
    """
    Prints the 9x9 Sudoku board to the console in a clear, readable format.
    Empty cells (0) are displayed as a dot ('.').
    """
    print("  -------------------------")
    for i in range(9):
        if i % 3 == 0 and i != 0:
            print("  |-------+-------+-------|")
        print(f"{i + 1} |", end=" ")
        for j in range(9):
            print(board[i][j] if board[i][j] != 0 else ".", end=" ")
            if (j + 1) % 3 == 0:
                print("|", end=" ")
        print()
    print("  -------------------------")
    print("    A B C   D E F   G H I")

def get_user_input():
    """
    Prompts the user for row, column, and value, and validates input format.
    Returns 0-indexed (row, col, value) or (None, None, None) if user quits.
    """
    while True:
        try:
            user_input = input("Enter move (row col value, e.g., 1 A 3) or 'q' to quit: ").strip().lower()
            if user_input == 'q':
                return None, None, None

            parts = user_input.split()
            if len(parts) != 3:
                print("Invalid input format. Please enter row, column, and value separated by spaces.")
                continue

            row_str, col_char, value_str = parts[0], parts[1], parts[2]

            # Validate row
            row = int(row_str)
            if not (1 <= row <= 9):
                print("Invalid row. Row must be between 1 and 9.")
                continue

            # Validate column (A-I)
            if not ('a' <= col_char <= 'i'):
                print("Invalid column. Column must be a letter from A to I.")
                continue
            col = ord(col_char) - ord('a') # Convert 'a' to 0, 'b' to 1, etc.

            # Validate value
            value = int(value_str)
            if not (0 <= value <= 9):
                print("Invalid value. Value must be between 0 and 9 (0 to clear a cell).")
                continue

            # Convert row to 0-indexed
            return row - 1, col, value
        except ValueError:
            print("Invalid input. Please ensure row and value are numbers, and column is a letter.")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
