using System;
using System.Windows;

namespace TextSplitterGui
{
    public partial class MainWindow : Window
    {
        private int currentPage = 1;
        private int totalPages = 3; // 仮に3ページとしてテスト

        public MainWindow()
        {
            InitializeComponent();
            UpdatePageLabel();
        }

        private void PrevButton_Click(object sender, RoutedEventArgs e)
        {
            if (currentPage > 1) currentPage--;
            UpdatePageLabel();
            Console.WriteLine("前へボタン: Page " + currentPage);
        }

        private void NextButton_Click(object sender, RoutedEventArgs e)
        {
            if (currentPage < totalPages) currentPage++;
            UpdatePageLabel();
            Console.WriteLine("次へボタン: Page " + currentPage);
        }

        private void CopyButton_Click(object sender, RoutedEventArgs e)
        {
            Console.WriteLine("コピー押された (Page " + currentPage + ")");
            CopiedCheckBox.IsChecked = true;
        }

        private void UpdatePageLabel()
        {
            PageLabel.Text = $"Page {currentPage}/{totalPages}";
            CopiedCheckBox.IsChecked = false;
        }
    }
}
