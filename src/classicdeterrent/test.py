import time
from core import MinecraftBot

def on_chat(user, message):
    name = user.name if user else "Server"
    print(f"[{name}] {message}")

def on_place(coords, block_id):
    print(f"Block {block_id} placed at {coords}")

def on_leave(player):
    print(f"{player.name} left the game.")


bot = MinecraftBot("127.0.0.1", 25565, "BotName")

bot.on("chat", on_chat)
bot.on("place", on_place)
bot.on("leave", on_leave)
bot.connect()


print("Bot is running. Press Ctrl+C to stop.")

try:
    while bot.running:
        time.sleep(1)
except KeyboardInterrupt:
    print("Disconnecting...")
    bot.disconnect()