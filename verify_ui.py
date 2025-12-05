from bot.menus import main_menu, main_reply_keyboard

def test_menus():
    print("Testing main_menu(True):")
    menu_on = main_menu(True)
    for row in menu_on.inline_keyboard:
        for btn in row:
            print(f"  [{btn.text}] -> {btn.callback_data}")

    print("\nTesting main_menu(False):")
    menu_off = main_menu(False)
    for row in menu_off.inline_keyboard:
        for btn in row:
            print(f"  [{btn.text}] -> {btn.callback_data}")

    print("\nTesting main_reply_keyboard(True):")
    reply_on = main_reply_keyboard(True)
    for row in reply_on.keyboard:
        for btn in row:
            print(f"  [{btn.text}]")

    print("\nTesting main_reply_keyboard(False):")
    reply_off = main_reply_keyboard(False)
    for row in reply_off.keyboard:
        for btn in row:
            print(f"  [{btn.text}]")

if __name__ == "__main__":
    test_menus()
