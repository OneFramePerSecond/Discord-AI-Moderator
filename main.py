import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
from openai import OpenAI
import asyncio
import json


load_dotenv()


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)


client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))


user_violations = {}

@bot.event
async def on_ready():
    print(f' Бот {bot.user} запущен!')
    print(f' Режим: AI-модерация')
    print(f' На {len(bot.guilds)} серверах')

@bot.command()
async def test(ctx):
    await ctx.send("🔄 Бот работает! Режим AI-модерации активен.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setup_moderation(ctx):

    existing_channel = discord.utils.get(ctx.guild.text_channels, name='ai-moderation-logs')
    
    if existing_channel:
        await ctx.send(f"ℹ️ Канал для логов уже существует: {existing_channel.mention}")
        return
    
    
    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(read_messages=False),
        ctx.guild.me: discord.PermissionOverwrite(read_messages=True),
        ctx.guild.owner: discord.PermissionOverwrite(read_messages=True)
    }
    

    for role in ctx.guild.roles:
        if role.permissions.administrator:
            overwrites[role] = discord.PermissionOverwrite(read_messages=True)
    
    channel = await ctx.guild.create_text_channel(
        'ai-moderation-logs',
        overwrites=overwrites,
        reason='Канал для логов AI-модерации'
    )
    
    embed = discord.Embed(
        title=" Настройка AI-модерации завершена",
        description=f"Канал для логов: {channel.mention}",
        color=0x00ff00
    )
    await ctx.send(embed=embed)

async def analyze_message_with_ai(message_content):
    """Анализирует сообщение с помощью OpenAI на токсичность"""
    try:
        response = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": """Ты AI-модератор. Проанализируй текст на:
                        1. Токсичность и оскорбления
                        2. Спам
                        3. Неприемлемый контент
                        4. Нарушения правил
                        
                        Ответь ТОЛЬКО в формате JSON:
                        {
                            "toxic": true/false,
                            "spam": true/false, 
                            "inappropriate": true/false,
                            "reason": "краткая причина",
                            "severity": "low/medium/high"
                        }
                        НИКАКОГО дополнительного текста, только JSON!"""
                    },
                    {
                        "role": "user", 
                        "content": message_content
                    }
                ],
                max_tokens=150,
                temperature=0.1
            )
        )
        
        if not response or not response.choices:
            print(" Пустой ответ от OpenAI")
            return None
            
        message_obj = response.choices[0].message
        if not message_obj or not message_obj.content:
            print(" Пустое содержимое в ответе OpenAI")
            return None
        

        analysis_text = message_obj.content.strip()
        print(f" Ответ AI: {analysis_text}")
        
        if not analysis_text:
            print(" Пустой анализ от AI")
            return None
        
        # Пытаемся распарсить JSON
        try:
            analysis_data = json.loads(analysis_text)
            return analysis_data
        except json.JSONDecodeError as e:
            print(f" Ошибка парсинга JSON: {e}")
            print(f" Полученный текст: {analysis_text}")
            
            analysis_text_lower = analysis_text.lower()
            return {
                "toxic": any(word in analysis_text_lower for word in ['toxic', 'оскорблен', 'нарушен', 'true']),
                "spam": any(word in analysis_text_lower for word in ['spam', 'спам', 'true']),
                "inappropriate": any(word in analysis_text_lower for word in ['inappropriate', 'неприемлем', 'true']),
                "reason": "Автоматический анализ (ошибка JSON)",
                "severity": "high" if any(word in analysis_text_lower for word in ['toxic', 'оскорблен']) else "low"
            }
        
    except Exception as e:
        print(f" Ошибка AI анализа: {e}")
        return None

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    

    if message.content.startswith('!'):
        await bot.process_commands(message)
        return
    
    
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
                        title=" Предупреждение модерации",
                        description="Ваше сообщение было расценено как нарушение правил сервера.",
                        color=0xff0000
                    )
                    warning_embed.add_field(name="Сообщение", value=message.content[:200], inline=False)
                    warning_embed.add_field(name="Причина", value=analysis.get("reason", "Нарушение правил"), inline=False)
                    warning_embed.add_field(name="Действие", value="Сообщение удалено", inline=False)
                    
                    try:
                        await message.author.send(embed=warning_embed)
                    except:
                        print(f" Не удалось отправить ЛС пользователю {message.author}")
                    
                    await message.delete()
                    
            
                    notification = await message.channel.send(
                        f" Сообщение от {message.author.mention} было удалено по причине нарушения правил.",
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
                    print(f" Ошибка при модерации: {e}")
        else:
            print(f"⚠️ AI вернул невалидный анализ для сообщения: {message.content}")
    
    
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
    
    # Топ нарушителей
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
            await ctx.send(" Не удалось проанализировать сообщение")

@bot.command()
@commands.has_permissions(administrator=True)
async def clear_user_violations(ctx, user: discord.Member):
    """Очистить историю нарушений для конкретного пользователя"""
    if user.id in user_violations:
        del user_violations[user.id]
        await ctx.send(f" История нарушений для {user.mention} очищена")
    else:
        await ctx.send(f"ℹ️ У {user.mention} нет нарушений")

@bot.command()
@commands.has_permissions(administrator=True)
async def clear_all_violations(ctx):
    """Очистить историю нарушений для всех пользователей"""
    user_violations.clear()
    await ctx.send(" История нарушений для всех пользователей очищена")



@bot.command()
@commands.is_owner()
async def invite(ctx):

    app_info = await bot.application_info()
    client_id = app_info.id
    
    permissions = 268437824 
    invite_url = f"https://discord.com/oauth2/authorize?client_id={client_id}&permissions={permissions}&scope=bot"
    
    embed = discord.Embed(
        title="Пригласи бота на другой сервер!",
        description=f"[Нажми здесь]({invite_url}) чтобы добавить бота",
        color=0x00ff00
    )
    embed.add_field(name="Ссылка", value=invite_url, inline=False)
    
    try:
        await ctx.author.send(embed=embed)
        await ctx.send("✅ Ссылка для приглашения отправлена в ЛС!")
    except:
        await ctx.send(embed=embed)


if __name__ == "__main__":
    token = os.getenv('DISCORD_TOKEN')
    openai_key = os.getenv('OPENAI_API_KEY')
    
    if token and openai_key:
        print("🔄 Запускаю AI-модератора...")
        print(f"✅ OpenAI ключ: {'*' * 10}{openai_key[-4:]}")
        bot.run(token)
    else:
        print("❌ Ошибка: Проверь токены в .env файле")
        print(f"Discord токен: {'✅' if token else '❌'}")
        print(f"OpenAI токен: {'✅' if openai_key else '❌'}")