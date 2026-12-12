# Troubleshooting: Bookings Not Showing in Admin Dashboard

## 🚨 **Problem Description**
Previous bookings are not showing in the "Recent Bookings" section of the admin dashboard, and drivers are not seeing their bookings in the "My Bookings" section.

## 🔍 **Root Causes & Solutions**

### **1. Database Migration Not Run**
**Problem**: The new 'REFUND' status and columns haven't been added to the database yet.

**Solution**: Run the migration
```bash
# Option 1: Use PowerShell script
./run-migration.ps1

# Option 2: Manual Supabase CLI
supabase db push
```

**Verification**: Check if 'REFUND' status exists in enum
```sql
SELECT unnest(enum_range(NULL::booking_status));
```

### **2. No Existing Bookings in Database**
**Problem**: The database might be empty or bookings were deleted.

**Solution**: Check if bookings exist
```sql
-- Check total count
SELECT COUNT(*) as total_bookings FROM bookings;

-- Check by status
SELECT status, COUNT(*) as count FROM bookings GROUP BY status;

-- View sample bookings
SELECT * FROM bookings LIMIT 5;
```

**If no bookings exist**: Create a test booking through the app first.

### **3. Row-Level Security (RLS) Policy Issues**
**Problem**: RLS policies might be blocking access to bookings.

**Solution**: Check RLS policies in Supabase dashboard
```sql
-- Check if RLS is enabled
SELECT schemaname, tablename, rowsecurity 
FROM pg_tables 
WHERE tablename = 'bookings';

-- Check RLS policies
SELECT * FROM pg_policies WHERE tablename = 'bookings';
```

**Fix**: Ensure admin user has proper access
```sql
-- Grant admin access to all bookings
CREATE POLICY "Admins can view all bookings" ON public.bookings
FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM public.profiles 
    WHERE id = auth.uid() AND role = 'admin'
  )
);
```

### **4. Database Connection Issues**
**Problem**: Supabase client might not be connecting properly.

**Solution**: Check connection in browser console
```javascript
// In browser console, check if supabase client is working
console.log('Supabase client:', supabase);
```

**Verification**: Test simple query
```javascript
// Test basic connection
const { data, error } = await supabase
  .from('bookings')
  .select('id')
  .limit(1);

console.log('Test query result:', { data, error });
```

### **5. TypeScript Type Mismatches**
**Problem**: New 'REFUND' status not recognized by TypeScript types.

**Solution**: Update Supabase types or use type assertions
```typescript
// Option 1: Use type assertion (temporary fix)
status: 'REFUND' as any

// Option 2: Regenerate types
npx supabase gen types typescript --project-id YOUR_PROJECT_ID > types.ts
```

## 🛠️ **Step-by-Step Debugging**

### **Step 1: Check Database Status**
```bash
./test-database.ps1
```

### **Step 2: Run Migration**
```bash
./run-migration.ps1
```

### **Step 3: Check Browser Console**
1. Open admin dashboard
2. Open browser developer tools (F12)
3. Check Console tab for errors
4. Look for the debug logs we added

### **Step 4: Verify Database Content**
Run these queries in Supabase SQL editor:
```sql
-- Check if bookings table exists and has data
SELECT COUNT(*) FROM bookings;

-- Check table structure
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'bookings';

-- Check enum values
SELECT unnest(enum_range(NULL::booking_status));
```

### **Step 5: Test RLS Policies**
```sql
-- Temporarily disable RLS for testing
ALTER TABLE public.bookings DISABLE ROW LEVEL SECURITY;

-- Test query
SELECT * FROM bookings LIMIT 5;

-- Re-enable RLS
ALTER TABLE public.bookings ENABLE ROW LEVEL SECURITY;
```

## 🔧 **Quick Fixes**

### **Fix 1: Force Refresh Data**
```typescript
// In AdminDashboard, add a refresh button
const forceRefresh = () => {
  setBookings([]);
  loadData();
};
```

### **Fix 2: Handle Missing Columns Gracefully**
```typescript
// In transformedBookings, add fallbacks
admin_processed: booking.admin_processed ?? false,
refund_amount: booking.refund_amount ?? 0,
refund_processed_at: booking.refund_processed_at ?? null,
refund_processed_by: booking.refund_processed_by ?? null
```

### **Fix 3: Add Error Boundaries**
```typescript
// Wrap the bookings section in error boundary
try {
  // Render bookings
} catch (error) {
  console.error('Error rendering bookings:', error);
  return <div>Error loading bookings. Please refresh.</div>;
}
```

## 📊 **Expected Debug Output**

When working correctly, you should see in browser console:
```
Raw bookings data: [Array of booking objects]
Number of bookings found: X
Transformed bookings: [Array of transformed bookings]
Number of transformed bookings: X
```

## 🚀 **Prevention for Future**

1. **Always run migrations** before testing new features
2. **Test with sample data** to ensure functionality works
3. **Add comprehensive error handling** in data loading functions
4. **Use TypeScript strict mode** to catch type issues early
5. **Regular database backups** before major schema changes

## 📞 **If Still Not Working**

1. Check Supabase project logs for errors
2. Verify environment variables are correct
3. Test with a fresh database
4. Check if the issue is specific to certain users/roles
5. Consider rolling back to previous working version

## 🎯 **Success Criteria**

The issue is resolved when:
- ✅ Admin dashboard shows all existing bookings
- ✅ Driver dashboard shows user's bookings
- ✅ New bookings can be created and displayed
- ✅ Refund functionality works correctly
- ✅ No console errors related to bookings 