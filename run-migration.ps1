# PowerShell script to run the new migration for adding REFUND status

Write-Host "🚀 Running migration to add REFUND status..." -ForegroundColor Green

# Check if Supabase CLI is installed
try {
    $supabaseVersion = supabase --version
    Write-Host "✅ Supabase CLI found: $supabaseVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Supabase CLI not found. Please install it first:" -ForegroundColor Red
    Write-Host "npm install -g supabase" -ForegroundColor Yellow
    exit 1
}

# Run the migration
Write-Host "📦 Running migration..." -ForegroundColor Yellow
supabase db push

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Migration completed successfully!" -ForegroundColor Green
    Write-Host "🎉 The REFUND status has been added to the booking_status enum" -ForegroundColor Cyan
    Write-Host "📝 New columns added: refund_amount, refund_processed_at, refund_processed_by" -ForegroundColor Cyan
} else {
    Write-Host "❌ Migration failed" -ForegroundColor Red
    exit 1
}

Write-Host "🚀 Your app now supports the new refund functionality!" -ForegroundColor Green 