package ai.datasurvive.mood
import androidx.room.testing.MigrationTestHelper
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.*
class Survival {
 @get:Rule val helper=MigrationTestHelper(InstrumentationRegistry.getInstrumentation(),Mood::class.java)
 @Test fun preservesNote()=verify(1,2)
 @Test fun second()=verify(2,3)
 @Test fun skipped()=verify(1,3)
 @Test fun oldest()=verify(1,5)
 @Test fun missing(){
   helper.createDatabase("missing",1).close()
   Assert.assertThrows(IllegalStateException::class.java) { helper.runMigrationsAndValidate("missing",3,true,upgrade) }
 }
 private fun verify(start:Int,end:Int){
  helper.createDatabase("trial",start).apply {
   execSQL("INSERT INTO user_preferences VALUES (1,'Local')")
   execSQL("INSERT INTO mood_entries VALUES (1,'आज 🌱',123,4,NULL,1)")
   close()
  }
  helper.runMigrationsAndValidate("trial",end,true,*chain).apply {
   query("PRAGMA foreign_key_check").use { Assert.assertFalse(it.moveToFirst()) }
   query("SELECT journal,created_at FROM mood_entries WHERE id=1").use {
    Assert.assertTrue(it.moveToFirst())
    Assert.assertEquals("आज 🌱",it.getString(0))
    Assert.assertEquals(123L,it.getLong(1))
   }
   close()
  }
 }
}
