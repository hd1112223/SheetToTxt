import os
import logging
import pandas as pd
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# TOKEN
TOKEN = "8743865003:AAFVqnqpXCNaV2TeC_cRzMdswRrv60JrZPw"

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"Assalamu Alaikum {user.first_name}! 👋\n\n"
        "আমি আপনার excel (.xlsx) বা .csv file থেকে phone number বের করে দিতে পারি।\n"
        "শুধু ফাইল টা পাঠান, আমি .txt ফাইল বানিয়ে ফেরত দিবো।"
    )

def extract_numbers(file_path):
    """Extracts phone numbers from CSV or XLSX files with robust header detection."""
    all_extracted_numbers = []
    possible_names = ['number', 'phone', 'mobile', 'contact', 'tele', 'cell', 'num', 'msisdn']

    def process_df(df):
        target_column = None
        
        # 1. Try to find header row by scanning first 20 rows
        # Sometimes pandas takes the title as header. We'll check the data rows too.
        current_cols = [str(c).lower() for c in df.columns]
        
        # Check if current headers already match
        for i, col in enumerate(df.columns):
            if any(name == str(col).lower() for name in possible_names):
                target_column = col
                break
        
        # 2. Search for headers in the first 20 rows of data
        if target_column is None:
            for idx, row in df.head(20).iterrows():
                row_vals = [str(v).lower() for v in row.values]
                for i, val in enumerate(row_vals):
                    if any(name == val or name in val for name in possible_names):
                        # Found a potential header row! 
                        # We'll use this column index
                        target_column = df.columns[i]
                        break
                if target_column is not None: break

        numbers = []
        if target_column is not None:
            # Get values from that column, starting from where we found it (if we did)
            raw_vals = df[target_column].dropna().astype(str).tolist()
            for val in raw_vals:
                clean = "".join(filter(str.isdigit, val))
                # STRICT LENGTH CHECK: 8 to 15 digits
                if 8 <= len(clean) <= 15:
                    numbers.append(clean)
        
        # 3. Fallback: If still nothing, scan the entire dataframe for anything that looks like a phone number
        if not numbers:
            for col in df.columns:
                vals = df[col].dropna().astype(str).tolist()
                for v in vals:
                    clean = "".join(filter(str.isdigit, v))
                    if 8 <= len(clean) <= 15:
                        numbers.append(clean)
        
        return numbers

    try:
        if file_path.lower().endswith('.csv'):
            try:
                df = pd.read_csv(file_path, encoding='utf-8')
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, encoding='latin1')
            all_extracted_numbers.extend(process_df(df))
        
        elif file_path.lower().endswith('.xlsx'):
            # Check all sheets
            xls = pd.ExcelFile(file_path)
            for sheet_name in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name=sheet_name)
                sheet_nums = process_df(df)
                all_extracted_numbers.extend(sheet_nums)
        else:
            return None
    except Exception as e:
        logging.error(f"Error processing file: {e}")
        return None

    # Remove duplicates but keep order
    seen = set()
    unique_numbers = [x for x in all_extracted_numbers if not (x in seen or seen.add(x))]
    
    return unique_numbers

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file = update.message.document
    file_name = file.file_name
    
    if not (file_name.lower().endswith('.xlsx') or file_name.lower().endswith('.csv')):
        await update.message.reply_text("দয়া করে শুধু .xlsx বা .csv ফাইল পাঠান। 🙏")
        return

    status_msg = await update.message.reply_text("⏳ ফাইল প্রসেস হচ্ছে... একটু অপেক্ষা করুন।")
    
    # Create temp directory if not exists
    temp_dir = os.path.join(os.getcwd(), 'temp_files')
    os.makedirs(temp_dir, exist_ok=True)
    
    file_path = os.path.join(temp_dir, file_name)
    
    try:
        # Download file
        new_file = await context.bot.get_file(file.file_id)
        await new_file.download_to_drive(file_path)
        
        # Extract numbers
        numbers = extract_numbers(file_path)
        
        if numbers:
            output_name = f"{os.path.splitext(file_name)[0]}_Numbers.txt"
            output_path = os.path.join(temp_dir, output_name)
            
            with open(output_path, "w", encoding="utf-8") as f:
                f.write("\n".join(numbers))
            
            # Send file back
            await update.message.reply_document(
                document=open(output_path, 'rb'), 
                filename=output_name,
                caption=f"✅ মোট {len(numbers)} টি ইউনিক নাম্বার পাওয়া গেছে।"
            )
            await status_msg.delete()
            
            # Small delay before cleanup to ensure file is sent
            os.remove(output_path)
        else:
            await update.message.reply_text("❌ ফাইলে কোনো ভ্যালিড ফোন নাম্বার পাওয়া যায়নি।")
            await status_msg.delete()
            
    except Exception as e:
        logging.error(f"Error handling document: {e}")
        await update.message.reply_text(f"⚠️ দুঃখিত, একটি সমস্যা হয়েছে: {str(e)}")
    finally:
        # Cleanup input file
        if os.path.exists(file_path):
            os.remove(file_path)

if __name__ == '__main__':
    if not TOKEN:
        print("Error: TELEGRAM_BOT_TOKEN environment variable is not set.")
    else:
        print("Bot start hoche...")
        app = ApplicationBuilder().token(TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
        
        app.run_polling()
