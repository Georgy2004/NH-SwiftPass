# PowerShell script to test database connection and check for existing bookings

Write-Host "🔍 Testing database connection and checking for existing bookings..." -ForegroundColor Green

# Check if Supabase CLI is installed
try {
    $supabaseVersion = supabase --version
    Write-Host "✅ Supabase CLI found: $supabaseVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Supabase CLI not found. Please install it first:" -ForegroundColor Red
    Write-Host "npm install -g supabase" -ForegroundColor Yellow
    exit 1
}

# Check database status
Write-Host "📊 Checking database status..." -ForegroundColor Yellow
supabase status

# Check if there are any existing bookings
Write-Host "📋 Checking for existing bookings..." -ForegroundColor Yellow
Write-Host "Run this SQL query in your Supabase dashboard:" -ForegroundColor Cyan
Write-Host ""
Write-Host "SELECT COUNT(*) as total_bookings FROM bookings;" -ForegroundColor White
Write-Host "SELECT status, COUNT(*) as count FROM bookings GROUP BY status;" -ForegroundColor White
Write-Host "SELECT * FROM bookings LIMIT 5;" -ForegroundColor White
Write-Host ""

# Check the current enum values
Write-Host "🔍 Check current booking_status enum values:" -ForegroundColor Cyan
Write-Host "SELECT unnest(enum_range(NULL::booking_status));" -ForegroundColor White
Write-Host ""

Write-Host "📝 If you see no bookings, the issue might be:" -ForegroundColor Yellow
Write-Host "1. No bookings have been created yet" -ForegroundColor White
Write-Host "2. Database migration hasn't been run" -ForegroundColor White
Write-Host "3. Row-level security policies are blocking access" -ForegroundColor White
Write-Host ""

Write-Host "🚀 To fix this, try:" -ForegroundColor Green
Write-Host "1. Run the migration: ./run-migration.ps1" -ForegroundColor White
Write-Host "2. Create a test booking through the app" -ForegroundColor White
Write-Host "3. Check RLS policies in Supabase dashboard" -ForegroundColor White 