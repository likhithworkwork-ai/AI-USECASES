from sudoku_generator import SudokuGenerator
from sudoku_game import SudokuGame
import os # For clearing screen

def clear_screen():
    # For Windows
    if os.name == 'nt':
        _ = os.system('cls')
    # For macOS and Linux
    else:
        _ = os.system('clear')

def display_board(board, initial_puzzle):
    clear_screen()
    print("\n+-------+-------+-------+")
    for r in range(9):
        for c in range(9):
            if c % 3 == 0:
                print("| ", end="")
            
            num = board[r][c]
            if num == 0:
                print("  ", end="")
            elif initial_puzzle[r][c] != 0:
                # Bold for initial numbers
                print(f"\033[1m{num}\033[0m ", end="") 
            else:
                # Regular for player-placed numbers
                print(f"{num} ", end="")
        print("|")
        if (r + 1) % 3 == 0:
            print("+-------+-------+-------+")

def get_user_move():
    """
    Prompts the user for a move or command.
    Returns (command_type, row, col, num)
    """
    while True:
        try:
            user_input = input("Enter move (row col num), 'r row col' to remove, 'q' to quit, 'n' for new game, 'h' for help: ").strip().lower()
            
            if user_input == 'q':
                return 'quit', None, None, None
            elif user_input == 'n':
                return 'new_game', None, None, None
            elif user_input == 'h':
                return 'help', None, None, None
            
            parts = user_input.split()
            if len(parts) == 3: # Place number: row col num
                row, col, num = int(parts[0]), int(parts[1]), int(parts[2])
                # Adjust to 0-indexed for internal logic
                return 'place', row - 1, col - 1, num
            elif len(parts) == 3 and parts[0] == 'r': # Remove number: r row col
                row, col = int(parts[1]), int(parts[2])
                # Adjust to 0-indexed
                return 'remove', row - 1, col - 1, None
            else:
                print("Invalid input format. Type 'h' for help.")
        except ValueError:
            print("Invalid input. Please ensure row, col, num are numbers.")
        except IndexError:
            print("Invalid input. Please provide all required arguments.")

def print_help():
    print("\n--- Sudoku Help ---")
    print("To place a number: Enter 'row col num' (e.g., '1 5 7' to place 7 at row 1, column 5).")
    print("To remove a number: Enter 'r row col' (e.g., 'r 1 5' to remove number at row 1, column 5).")
    print("To start a new game: Enter 'n'.")
    print("To quit the current game: Enter 'q'.")
    print("Rows and columns are 1-indexed (from 1 to 9).")
    print("Numbers to place must be between 1 and 9.")
    print("Pre-filled numbers are shown in bold and cannot be changed.")
    print("-------------------\n")

def main():
    print("Welcome to Sudoku!")
    generator = SudokuGenerator()

    while True:
        print("\n--- Main Menu ---")
        print("1. Start New Game")
        print("2. Quit")
        
        choice = input("Enter your choice (1 or 2): ").strip()

        if choice == '1':
            difficulty_input = input("Enter desired number of empty cells (e.g., 30-60, default 45): ").strip()
            try:
                empty_cells = int(difficulty_input) if difficulty_input else 45
                if not (10 <= empty_cells <= 70): # Reasonable range for a playable game
                    print("Difficulty must be between 10 and 70 empty cells. Using default 45.")
                    empty_cells = 45
            except ValueError:
                print("Invalid difficulty. Using default 45 empty cells.")
                empty_cells = 45

            print(f"Generating a new puzzle with {empty_cells} empty cells...")
            initial_puzzle = generator.generate_sudoku_puzzle(empty_cells=empty_cells)
            game = SudokuGame(initial_puzzle)
            
            print("\n--- Game Started ---")
            game_active = True
            while game_active:
                display_board(game.get_board(), game.get_initial_puzzle())
                
                command, row, col, num = get_user_move()

                if command == 'quit':
                    print("Quitting current game. Returning to main menu.")
                    game_active = False
                elif command == 'new_game':
                    print("Starting a new game. Returning to main menu.")
                    game_active = False
                elif command == 'help':
                    print_help()
                    input("Press Enter to continue...") # Pause after help
                elif command == 'place':
                    success, message = game.place_number(row, col, num)
                    print(message)
                    if success and game.is_game_won():
                        display_board(game.get_board(), game.get_initial_puzzle())
                        print("\nCongratulations! You've solved the Sudoku puzzle!")
                        game_active = False
                elif command == 'remove':
                    success, message = game.remove_number(row, col)
                    print(message)
                else:
                    print("Unknown command or invalid input. Type 'h' for help.")

        elif choice == '2':
            print("Thanks for playing Sudoku! Goodbye.")
            break
        else:
            print("Invalid choice. Please enter '1' or '2'.")

if __name__ == "__main__":
    main()
