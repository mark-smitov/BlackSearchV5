from interface.commands import run_command
from interface.draw import show_interface


def main():
    while True:
        show_interface()

        try:
            choice = input(" Введите номер команды: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n")
            break

        if not choice:
            continue

        if choice.isdigit():
            choice = str(int(choice))

        if choice == "0":
            print("\n Завершение работы...\n")
            break

        try:
            handled = run_command(choice)
        except Exception as e:
            print(f"\n [!] Ошибка в модуле: {e}")
            input(" Нажмите Enter для продолжения...")
            continue

        if not handled:
            print("\n [!] Неверная команда. Попробуйте снова.")
            input(" Нажмите Enter для продолжения...")
