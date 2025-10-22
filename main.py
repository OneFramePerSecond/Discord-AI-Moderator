import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
import asyncio
import json

load_dotenv()


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)


user_violations = {}


TARGET_USER_ID = 532952592213344287 
async def analyze_message_with_ai(message_content):
    try:
    
        toxic_words = [
            'гнида', 'мудак', 'ублюдок', 'тварь', 'сволочь', 'подонок', 'кретин', 'дебил', 
            'идиот', 'дурак', 'тупица', 'придурок', 'отстой', 'хрен', 'бля', 'хуй', 'пизда',
            'ебать', 'нахрен', 'похуй', 'заебись'
        ]
        
        
        spam_phrases = [
            'купите', 'бесплатно', 'акция', 'скидка', 'реклама', 'заходи', 'подпишись',
            'получить деньги', 'быстрый заработок', 'работа на дому'
        ]
        
        message_lower = message_content.lower()
        
        
        toxic = any(word in message_lower for word in toxic_words)
        
        # Проверяем на спам
        spam = any(phrase in message_lower for phrase in spam_phrases)
        

        if toxic:
            severity = "high"
            reason = "Обнаружены нецензурные выражения или оскорбления"
        elif spam:
            severity = "medium" 
            reason = "Возможный спам или реклама"
        else:
            severity = "low"
            reason = "Сообщение соответствует правилам"
        
        analysis_data = {
            "toxic": toxic,
            "spam": spam,
            "inappropriate": toxic,  
            "reason": reason,
            "severity": severity
        }
        
        print(f"🔍 Локальный анализ для '{message_content}': {analysis_data}")
        return analysis_data
        
    except Exception as e:
        print(f"❌ Ошибка локального анализа: {e}")
        return None

@bot.event
async def on_ready():
    print(f' Бот {bot.user} запущен!')
    print(f' Режим: AI-модерация + Позитивные ответы')
    print(f' На {len(bot.guilds)} серверах')
    if TARGET_USER_ID:
        target_user = await bot.fetch_user(TARGET_USER_ID)
        print(f' Отслеживаю пользователя: {target_user.name}')

@bot.command()
async def test(ctx):

    await ctx.send("🔄 Бот работает! Режим AI-модерации активен.")

@bot.command()
@commands.has_permissions(administrator=True)
async def set_target_user(ctx, user: discord.Member):
    global TARGET_USER_ID
    TARGET_USER_ID = user.id
    
    embed = discord.Embed(
        title=" Целевой пользователь установлен",
        description=f"Теперь бот будет отвечать 'Позитив' на сообщения {user.mention}",
        color=0x00ff00
    )
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(administrator=True)
async def remove_target_user(ctx):
    global TARGET_USER_ID
    TARGET_USER_ID = None
    
    embed = discord.Embed(
        title=" Позитивные ответы отключены",
        description="Бот больше не будет отвечать на сообщения конкретного пользователя",
        color=0xff9900
    )
    await ctx.send(embed=embed)

@bot.command()
async def target_info(ctx):
    
    if TARGET_USER_ID:
        try:
            target_user = await bot.fetch_user(TARGET_USER_ID)
            embed = discord.Embed(
                title=" Текущий целевой пользователь",
                description=f"Бот отвечает 'Позитив' на сообщения {target_user.mention}",
                color=0x00ff00
            )
        except:
            embed = discord.Embed(
                title=" Текущий целевой пользователь",
                description=f"ID: {TARGET_USER_ID} (пользователь не найден)",
                color=0xff9900
            )
    else:
        embed = discord.Embed(
            title=" Целевой пользователь не установлен",
            description="Используйте `!set_target_user @user` чтобы установить",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.event
async def on_message(message):
    
    if message.author.bot:
        return
    
    
    if message.content.startswith('!'):
        await bot.process_commands(message)
        return
    
    
    if TARGET_USER_ID and message.author.id == TARGET_USER_ID:
        await message.reply("Позитив")
        print(f" Ответил 'Позитив' на сообщение от {message.author.name}")
    
    
    if len(message.content) > 3:
        analysis = await analyze_message_with_ai(message.content)
        
        if analysis and isinstance(analysis, dict):
            print(f"🔍 AI анализ для '{message.content}': {analysis}")
            

            log_channel = discord.utils.get(message.guild.text_channels, name='ai-moderation-logs')
            if log_channel:
                
                color_map = {"low": 0x00ff00, "medium": 0xff9900, "high": 0xff0000}
                color = color_map.get(analysis.get("severity", "low"), 0x00ff00)
                
                embed = discord.Embed(
                    title=" AI Модерация",
                    description=f"Сообщение от {message.author.mention}",
                    color=color
                )
                embed.add_field(name="Сообщение", value=message.content[:500], inline=False)
                embed.add_field(name="Токсичность", value="✅ Да" if analysis.get("toxic") else "❌ Нет", inline=True)
                embed.add_field(name="Спам", value="✅ Да" if analysis.get("spam") else "❌ Нет", inline=True)
                embed.add_field(name="Серьезность", value=analysis.get("severity", "low").upper(), inline=True)
                embed.add_field(name="Причина", value=analysis.get("reason", "Не указана"), inline=False)
                
                await log_channel.send(embed=embed)
            
            
            if analysis.get("severity") == "high" and (analysis.get("toxic") or analysis.get("inappropriate")):
                try:
                    
                    warning_embed = discord.Embed(
                        title="⚠️ Предупреждение модерации",
                        description="Ваше сообщение было расценено как нарушение правил сервера.",
                        color=0xff0000
                    )
                    warning_embed.add_field(name="Сообщение", value=message.content[:200], inline=False)
                    warning_embed.add_field(name="Причина", value=analysis.get("reason", "Нарушение правил"), inline=False)
                    warning_embed.add_field(name="Действие", value="Сообщение удалено", inline=False)
                    
                    try:
                        await message.author.send(embed=warning_embed)
                    except:
                        print(f"❌ Не удалось отправить ЛС пользователю {message.author}")
                    
                    await message.delete()
                    
                    
                    notification = await message.channel.send(
                        f"🚫 Сообщение от {message.author.mention} было удалено по причине нарушения правил.",
                        delete_after=10.0
                    )
                    
                
                    if message.author.id not in user_violations:
                        user_violations[message.author.id] = []
                    user_violations[message.author.id].append({
                        "message": message.content,
                        "reason": analysis.get("reason", "Нарушение правил"),
                        "timestamp": message.created_at.isoformat()
                    })
                    
                except Exception as e:
                    print(f"❌ Ошибка при модерации: {e}")
        else:
            print(f"⚠️ Не удалось проанализировать сообщение: {message.content}")
    
    
    await bot.process_commands(message)

@bot.command()
@commands.has_permissions(administrator=True) 
async def mod_stats(ctx):
    
    total_violations = sum(len(violations) for violations in user_violations.values())
    
    embed = discord.Embed(
        title=" Статистика AI-модерации",
        color=0x00ff00
    )
    embed.add_field(name="Всего нарушений", value=total_violations, inline=True)
    embed.add_field(name="Уникальных нарушителей", value=len(user_violations), inline=True)
    
    
    if user_violations:
        top_offenders = sorted(user_violations.items(), key=lambda x: len(x[1]), reverse=True)[:5]
        offenders_text = ""
        for user_id, violations in top_offenders:
            user = bot.get_user(user_id)
            username = user.name if user else f"ID: {user_id}"
            offenders_text += f"{username}: {len(violations)} нарушений\n"
        
        embed.add_field(name="Топ нарушителей", value=offenders_text, inline=False)
    
    await ctx.send(embed=embed)

@bot.command()
async def check_message(ctx, *, message):
    
    async with ctx.typing():
        analysis = await analyze_message_with_ai(message)
        
        if analysis and isinstance(analysis, dict):
            color_map = {"low": 0x00ff00, "medium": 0xff9900, "high": 0xff0000}
            color = color_map.get(analysis.get("severity", "low"), 0x00ff00)
            
            embed = discord.Embed(
                title="🔍 Анализ сообщения",
                color=color
            )
            embed.add_field(name="Сообщение", value=message[:500], inline=False)
            embed.add_field(name="Токсичность", value="✅ Да" if analysis.get("toxic") else "❌ Нет", inline=True)
            embed.add_field(name="Спам", value="✅ Да" if analysis.get("spam") else "❌ Нет", inline=True)
            embed.add_field(name="Неприемлемый контент", value="✅ Да" if analysis.get("inappropriate") else "❌ Нет", inline=True)
            embed.add_field(name="Серьезность", value=analysis.get("severity", "low").upper(), inline=True)
            embed.add_field(name="Причина", value=analysis.get("reason", "Не указана"), inline=False)
            
            await ctx.send(embed=embed)
        else:
            await ctx.send("❌ Не удалось проанализировать сообщение")

@bot.command()
@commands.has_permissions(administrator=True)
async def clear_user_violations(ctx, user: discord.Member):
    
    if user.id in user_violations:
        del user_violations[user.id]
        await ctx.send(f"✅ История нарушений для {user.mention} очищена")
    else:
        await ctx.send(f"ℹ️ У {user.mention} нет нарушений")

@bot.command()
@commands.has_permissions(administrator=True)
async def clear_all_violations(ctx):
    
    user_violations.clear()
    await ctx.send("✅ История нарушений для всех пользователей очищена")


if __name__ == "__main__":
    token = os.getenv('DISCORD_TOKEN')
    
    if token:
        print("🔄 Запускаю AI-модератора с функцией позитивных ответов...")
        bot.run(token)
    else:
        print("❌ Ошибка: Discord токен не найден в .env файле")